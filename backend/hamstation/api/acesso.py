# SPDX-License-Identifier: GPL-3.0-or-later
"""Login, usuários e auditoria (seção 16.2 e 16.3)."""

from __future__ import annotations

import hmac
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from hamstation.core.acesso import Acesso, ErroAcesso, SessaoAtiva, eh_loopback
from hamstation.core.auditoria import RegistroAuditoria

router = APIRouter(prefix="/api/v1/acesso", tags=["acesso"])

COOKIE = "hamstation_sessao"
CABECALHO_CSRF = "X-CSRF-Token"
#: Prova de que o pedido veio da interface, e não de um formulário de outro site.
CABECALHO_ESTACAO = "X-Estacao"


def origem(request: Request) -> str:
    return request.client.host if request.client else "desconhecida"


#: Cabeçalhos que um proxy reverso acrescenta. Com qualquer um deles, o pedido
#: veio de outra máquina passando pelo proxy, mesmo chegando pelo 127.0.0.1.
CABECALHOS_DE_PROXY = ("forwarded", "x-forwarded-for", "x-forwarded-host", "x-real-ip", "via")


def na_estacao(request: Request) -> bool:
    """O pedido veio da própria estação (o navegador da tela de 7")?

    Loopback **e** nenhum cabeçalho de proxy (pendência S8): atrás de um proxy
    na mesma máquina, todo acesso da rede chegaria pelo 127.0.0.1 e ganharia as
    exceções sem login. A instalação no Pi (Fase 7a) serve o Hub direto, sem
    proxy; um proxy que não acrescente esses cabeçalhos não é suportado.
    """
    if not eh_loopback(origem(request)):
        return False
    return not any(c in request.headers for c in CABECALHOS_DE_PROXY)


def sessao_atual(request: Request) -> SessaoAtiva | None:
    acesso: Acesso = request.app.state.acesso
    return acesso.sessao(request.cookies.get(COOKIE))


def csrf_confere(request: Request, sessao: SessaoAtiva) -> bool:
    """O cabeçalho CSRF bate com o da sessão? Comparação em tempo constante."""
    enviado = request.headers.get(CABECALHO_CSRF) or ""
    return hmac.compare_digest(enviado.encode(), sessao.csrf.encode())


def exigir(
    request: Request,
    perfil: str,
    acao: str | None = None,
    detalhes: dict | None = None,
    so_rede_local: bool = True,
) -> SessaoAtiva:
    """Confere rede local, sessão, perfil e CSRF. Com ``acao``, a recusa vai para a auditoria."""
    acesso: Acesso = request.app.state.acesso
    sessao = sessao_atual(request)
    motivo, status = None, 403
    if so_rede_local and not acesso.eh_local(origem(request)):
        motivo = "comandos que afetam a transmissão só são aceitos da rede local"
    elif sessao is None:
        motivo, status = "é preciso entrar com usuário e senha", 401
    elif not sessao.pode(perfil):
        motivo = f"é preciso o perfil {perfil}"
    elif request.method not in ("GET", "HEAD") and not csrf_confere(request, sessao):
        motivo = "pedido sem o código de proteção (CSRF); recarregue a página"
    if motivo:
        if acao:
            auditoria: RegistroAuditoria = request.app.state.auditoria
            auditoria.registrar(
                acao,
                "recusado",
                usuario=sessao.usuario if sessao else None,
                origem=origem(request),
                motivo=motivo,
                detalhes=detalhes,
            )
        raise HTTPException(status, motivo)
    assert sessao is not None  # noqa: S101 (garantido pelas verificações acima)
    return sessao


def ajuste_da_estacao(request: Request) -> None:
    """Dependência das rotas que mudam ajustes da estação (brilho, preferências, alertas).

    Na tela da própria estação (loopback) vale sem login, como a parada rápida,
    desde que o pedido traga ``X-Estacao: 1``: um site de fora não consegue
    mandar esse cabeçalho sem a autorização do CORS, que o servidor não dá.
    Pela rede, exige o perfil operador, a rede local e o código CSRF.
    """
    if na_estacao(request) and request.headers.get(CABECALHO_ESTACAO) == "1":
        return
    exigir(request, "operador")


def _cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE, token, httponly=True, samesite="strict", path="/", max_age=12 * 3600
    )


class Credenciais(BaseModel):
    nome: str = Field(min_length=1, max_length=40)
    senha: str = Field(min_length=1, max_length=200)


class NovoUsuario(Credenciais):
    perfil: Literal["operador", "administrador"]


class EstadoAcesso(BaseModel):
    existe_administrador: bool
    usuario: str | None
    perfil: str
    csrf: str | None
    rede_local: bool
    nesta_estacao: bool


@router.get("/estado", response_model=EstadoAcesso, summary="Quem está conectado")
def estado(request: Request) -> EstadoAcesso:
    acesso: Acesso = request.app.state.acesso
    sessao = sessao_atual(request)
    return EstadoAcesso(
        existe_administrador=acesso.existe_administrador(),
        usuario=sessao.usuario if sessao else None,
        perfil=sessao.perfil if sessao else "visitante",
        csrf=sessao.csrf if sessao else None,
        rede_local=acesso.eh_local(origem(request)),
        nesta_estacao=na_estacao(request),
    )


def _entrar(request: Request, response: Response, nome: str, senha: str) -> EstadoAcesso:
    acesso: Acesso = request.app.state.acesso
    auditoria: RegistroAuditoria = request.app.state.auditoria
    try:
        nova = acesso.entrar(nome, senha, origem(request))
    except ErroAcesso as erro:
        auditoria.registrar(
            "login", "recusado", usuario=nome[:40], origem=origem(request), motivo=erro.motivo
        )
        raise HTTPException(erro.status, erro.motivo) from None
    auditoria.registrar("login", "ok", usuario=nova.sessao.usuario, origem=origem(request))
    _cookie(response, nova.token)
    return EstadoAcesso(
        existe_administrador=True,
        usuario=nova.sessao.usuario,
        perfil=nova.sessao.perfil,
        csrf=nova.sessao.csrf,
        rede_local=True,
        nesta_estacao=na_estacao(request),
    )


@router.post(
    "/primeiro-administrador",
    response_model=EstadoAcesso,
    summary="Criar o primeiro administrador (só na própria estação)",
)
def primeiro_administrador(
    request: Request, response: Response, dados: Credenciais
) -> EstadoAcesso:
    acesso: Acesso = request.app.state.acesso
    auditoria: RegistroAuditoria = request.app.state.auditoria
    if acesso.existe_administrador():
        raise HTTPException(409, "já existe um administrador")
    if not na_estacao(request):
        motivo = "o primeiro administrador só pode ser criado na própria estação"
        auditoria.registrar(
            "criar_administrador",
            "recusado",
            usuario=dados.nome[:40],
            origem=origem(request),
            motivo=motivo,
        )
        raise HTTPException(403, motivo)
    try:
        acesso.criar_usuario(dados.nome, dados.senha, "administrador")
    except ErroAcesso as erro:
        raise HTTPException(erro.status, erro.motivo) from None
    auditoria.registrar("criar_administrador", "ok", usuario=dados.nome, origem=origem(request))
    return _entrar(request, response, dados.nome, dados.senha)


@router.post("/entrar", response_model=EstadoAcesso, summary="Entrar")
def entrar(request: Request, response: Response, dados: Credenciais) -> EstadoAcesso:
    acesso: Acesso = request.app.state.acesso
    if not acesso.eh_local(origem(request)):
        raise HTTPException(403, "o login só é aceito da rede local")
    return _entrar(request, response, dados.nome, dados.senha)


@router.post("/sair", status_code=204, summary="Sair")
def sair(request: Request, response: Response) -> None:
    sessao = exigir(request, "operador", so_rede_local=False)
    request.app.state.acesso.sair(request.cookies.get(COOKIE))
    request.app.state.auditoria.registrar(
        "logout", "ok", usuario=sessao.usuario, origem=origem(request)
    )
    response.delete_cookie(COOKIE, path="/")


@router.get("/usuarios", summary="Usuários (administrador)")
def usuarios(request: Request) -> list[dict[str, object]]:
    exigir(request, "administrador")
    return request.app.state.acesso.listar_usuarios()


@router.post("/usuarios", status_code=201, summary="Criar usuário (administrador)")
def criar_usuario(request: Request, dados: NovoUsuario) -> dict[str, str]:
    sessao = exigir(
        request,
        "administrador",
        acao="criar_usuario",
        detalhes={"nome": dados.nome, "perfil": dados.perfil},
    )
    try:
        request.app.state.acesso.criar_usuario(dados.nome, dados.senha, dados.perfil)
    except ErroAcesso as erro:
        raise HTTPException(erro.status, erro.motivo) from None
    request.app.state.auditoria.registrar(
        "criar_usuario",
        "ok",
        usuario=sessao.usuario,
        origem=origem(request),
        detalhes={"nome": dados.nome, "perfil": dados.perfil},
    )
    return {"nome": dados.nome, "perfil": dados.perfil}


@router.post("/usuarios/{nome}/desativar", summary="Desativar usuário (administrador)")
def desativar(request: Request, nome: str) -> dict[str, str]:
    sessao = exigir(request, "administrador", acao="desativar_usuario", detalhes={"nome": nome})
    try:
        request.app.state.acesso.desativar(nome)
    except ErroAcesso as erro:
        raise HTTPException(erro.status, erro.motivo) from None
    request.app.state.auditoria.registrar(
        "desativar_usuario",
        "ok",
        usuario=sessao.usuario,
        origem=origem(request),
        detalhes={"nome": nome},
    )
    return {"nome": nome}


@router.get("/auditoria", summary="Registro de auditoria (operador ou administrador)")
def auditoria(request: Request, limite: int = Query(200, ge=1, le=1000)) -> list[dict[str, object]]:
    exigir(request, "operador", so_rede_local=False)
    return request.app.state.auditoria.listar(limite)
