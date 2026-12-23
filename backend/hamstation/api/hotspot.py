# SPDX-License-Identifier: GPL-3.0-or-later
"""Transmissão e serviços do hotspot (seção 16; Fase 6, entregas 6b a 6d).

Toda rota que muda algo exige rede local, login, o perfil certo e o código
CSRF, e grava na auditoria tanto o que foi feito quanto o que foi recusado.
A única exceção é a parada rápida, que só reduz o risco: na própria estação
(o navegador da tela de 7") ela funciona sem login.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from hamstation.api.acesso import csrf_confere, exigir, na_estacao, origem, sessao_atual
from hamstation.core import faixas
from hamstation.core.acesso import Acesso
from hamstation.core.alertas import Nivel
from hamstation.core.auditoria import RegistroAuditoria
from hamstation.modules.mmdvm import ini, repetidora
from hamstation.modules.mmdvm.servicos import ErroServico
from hamstation.modules.mmdvm.transmissao import Pedido, Recusa, Transmissao, divergencia, estado

router = APIRouter(prefix="/api/v1/hotspot", tags=["hotspot"])

#: A parada sem login exige este cabeçalho: um site de fora não consegue mandá-lo.
CABECALHO_PARADA = "X-Parada-Rapida"


def _auditoria(request: Request) -> RegistroAuditoria:
    return request.app.state.auditoria


def _transmissao(request: Request) -> Transmissao:
    return request.app.state.transmissao


def _config_mmdvm(request: Request) -> dict[str, Any] | None:
    """Resumo do arquivo do MMDVMHost, se existir e for legível."""
    caminho = ini.encontrar(request.app.state.settings.mmdvm_ini)
    if caminho is None:
        return None
    try:
        return ini.ler(caminho)
    except (OSError, ValueError):
        return None


class PedidoTransmissao(BaseModel):
    indicativo: str = Field(min_length=3, max_length=10)
    classe: str = Field(pattern=r"^[ABC]$")
    rx_hz: int = Field(ge=1_000_000, le=6_000_000_000)
    tx_hz: int = Field(ge=1_000_000, le=6_000_000_000)
    responsavel: bool = False


class Confirmacao(BaseModel):
    codigo: str = Field(min_length=10, max_length=60)


class Iniciar(BaseModel):
    confirmo: bool = False


@router.get("/transmissao", summary="TX liberado ou bloqueado, e por quê")
def ver_transmissao(request: Request) -> dict[str, Any]:
    return estado(request.app.state.settings.data_dir)


@router.get("/repetidora", summary="Regras de repetidora no hotspot duplex (Ato 3448/2026)")
def ver_repetidora(request: Request) -> dict[str, Any]:
    """Só leitura. Devolve o resultado de cada regra, nunca o conteúdo do arquivo."""
    caminho = ini.encontrar(request.app.state.settings.mmdvm_ini)
    if caminho is None:
        return {
            "aplica": False,
            "motivo": "arquivo de configuração do MMDVMHost não encontrado",
            "modos": [],
            "regras": [],
            "faltando": 0,
        }
    try:
        return repetidora.conferir(caminho)
    except (OSError, ValueError) as erro:
        raise HTTPException(422, str(erro)) from None


@router.post("/faixas/validar", summary="Confirmar que a tabela de faixas foi conferida")
def validar_faixas(request: Request) -> dict[str, Any]:
    data_dir = request.app.state.settings.data_dir
    tabela = faixas.carregar_tabela(data_dir)
    detalhes = {"versao_faixas": tabela["versao"]}
    sessao = exigir(request, "administrador", acao="validar_faixas", detalhes=detalhes)
    dados = faixas.validar(data_dir, tabela, sessao.usuario)
    _auditoria(request).registrar(
        "validar_faixas", "ok", usuario=sessao.usuario, origem=origem(request), detalhes=detalhes
    )
    return dados


@router.post("/transmissao/preparar", summary="Conferir uma mudança e pedir confirmação")
def preparar(request: Request, dados: PedidoTransmissao) -> dict[str, Any]:
    detalhes = dados.model_dump(exclude={"responsavel"})
    sessao = exigir(request, "administrador", acao="preparar_transmissao", detalhes=detalhes)
    try:
        return _transmissao(request).preparar(Pedido(**dados.model_dump()), sessao.usuario)
    except Recusa as recusa:
        _auditoria(request).registrar(
            "preparar_transmissao",
            "recusado",
            usuario=sessao.usuario,
            origem=origem(request),
            motivo=recusa.motivo,
            detalhes=detalhes,
        )
        raise HTTPException(422, recusa.motivo) from None


@router.post("/transmissao/confirmar", summary="Aplicar a mudança preparada")
def confirmar(request: Request, dados: Confirmacao) -> dict[str, Any]:
    sessao = exigir(request, "administrador", acao="liberar_transmissao")
    try:
        aplicado = _transmissao(request).confirmar(dados.codigo, sessao.usuario)
    except Recusa as recusa:
        _auditoria(request).registrar(
            "liberar_transmissao",
            "recusado",
            usuario=sessao.usuario,
            origem=origem(request),
            motivo=recusa.motivo,
        )
        raise HTTPException(422, recusa.motivo) from None
    detalhes = {k: aplicado[k] for k in ("indicativo", "classe", "rx_hz", "tx_hz", "versao_faixas")}
    _auditoria(request).registrar(
        "liberar_transmissao",
        "ok",
        usuario=sessao.usuario,
        origem=origem(request),
        detalhes=detalhes,
    )
    request.app.state.alertas.disparar(
        categoria="tx",
        nivel=Nivel.ATENCAO,
        titulo="TX do hotspot liberado",
        mensagem=f"{sessao.usuario} liberou o TX: RX {faixas.mhz(aplicado['rx_hz'])}, "
        f"TX {faixas.mhz(aplicado['tx_hz'])}.",
        dados=detalhes,
    )
    return estado(request.app.state.settings.data_dir)


@router.post("/transmissao/bloquear", summary="Bloquear o TX do hotspot")
def bloquear(request: Request) -> dict[str, Any]:
    sessao = exigir(request, "administrador", acao="bloquear_transmissao")
    _transmissao(request).bloquear(sessao.usuario)
    _auditoria(request).registrar(
        "bloquear_transmissao", "ok", usuario=sessao.usuario, origem=origem(request)
    )
    return estado(request.app.state.settings.data_dir)


@router.get("/servicos", summary="Estado do MMDVMHost e dos gateways")
async def servicos(request: Request) -> dict[str, Any]:
    controle = request.app.state.controle_hotspot
    try:
        lista = [s.como_dict() for s in await controle.estados()]
        erro = None
    except ErroServico as e:
        lista, erro = [], str(e)
    return {"disponivel": controle.disponivel, "motivo": controle.motivo or erro, "servicos": lista}


@router.post("/parar", summary="Parada rápida: para o MMDVMHost (e o TX do hotspot)")
async def parar(request: Request) -> dict[str, Any]:
    """Sempre disponível. Na própria estação, sem login; na rede local, com login."""
    acesso: Acesso = request.app.state.acesso
    sessao = sessao_atual(request)
    endereco = origem(request)
    usuario = sessao.usuario if sessao else None
    if na_estacao(request) and request.headers.get(CABECALHO_PARADA) == "1":
        pass  # na tela da estação: quem está ali pode parar
    elif sessao is None or not acesso.eh_local(endereco) or not csrf_confere(request, sessao):
        motivo = "parada pela rede: entre com usuário e senha (na tela da estação não precisa)"
        _auditoria(request).registrar(
            "parada_rapida", "recusado", usuario=usuario, origem=endereco, motivo=motivo
        )
        raise HTTPException(401 if sessao is None else 403, motivo)
    controle = request.app.state.controle_hotspot
    try:
        await controle.parar()
    except ErroServico as erro:
        _auditoria(request).registrar(
            "parada_rapida", "erro", usuario=usuario, origem=endereco, motivo=str(erro)
        )
        raise HTTPException(502, f"não foi possível parar o MMDVMHost: {erro}") from None
    _auditoria(request).registrar("parada_rapida", "ok", usuario=usuario, origem=endereco)
    request.app.state.alertas.disparar(
        categoria="tx",
        nivel=Nivel.ATENCAO,
        titulo="Hotspot parado",
        mensagem=f"Parada rápida por {usuario or 'quem estava na tela da estação'}.",
    )
    return await servicos(request)


@router.post("/iniciar", summary="Iniciar o MMDVMHost (administrador, TX liberado)")
async def iniciar(request: Request, dados: Iniciar) -> dict[str, Any]:
    sessao = exigir(request, "administrador", acao="iniciar_hotspot")
    situacao = estado(request.app.state.settings.data_dir)
    motivo = None
    if not situacao["liberado"]:
        motivo = f"TX bloqueado: {situacao['motivo']}"
    elif diferenca := divergencia(situacao["configuracao"], _config_mmdvm(request)):
        motivo = f"o arquivo do MMDVMHost está com {diferenca}: acerte antes de iniciar"
    elif not dados.confirmo:
        motivo = "confirme que quer iniciar o hotspot (ele passa a transmitir)"
    if motivo:
        _auditoria(request).registrar(
            "iniciar_hotspot",
            "recusado",
            usuario=sessao.usuario,
            origem=origem(request),
            motivo=motivo,
        )
        raise HTTPException(409, motivo)
    try:
        await request.app.state.controle_hotspot.iniciar()
    except ErroServico as erro:
        _auditoria(request).registrar(
            "iniciar_hotspot",
            "erro",
            usuario=sessao.usuario,
            origem=origem(request),
            motivo=str(erro),
        )
        raise HTTPException(502, f"não foi possível iniciar o MMDVMHost: {erro}") from None
    config = situacao["configuracao"]
    _auditoria(request).registrar(
        "iniciar_hotspot",
        "ok",
        usuario=sessao.usuario,
        origem=origem(request),
        detalhes={"rx_hz": config["rx_hz"], "tx_hz": config["tx_hz"]},
    )
    return await servicos(request)


@router.get("/importar", summary="Sugestão a partir da configuração do MMDVMHost/Pi-Star")
def importar(request: Request) -> dict[str, Any]:
    """Lê a configuração do MMDVMHost/Pi-Star e devolve só o que ajuda a preencher (sem segredos).

    Nada é gravado no MMDVMHost: o administrador confere e confirma no painel,
    pelas mesmas duas etapas de qualquer mudança (entrega 6d).
    """
    exigir(request, "administrador")
    caminho = ini.encontrar(request.app.state.settings.mmdvm_ini)
    if caminho is None:
        raise HTTPException(404, "arquivo de configuração do MMDVMHost não encontrado")
    try:
        resumo = ini.ler(caminho)
    except (OSError, ValueError) as erro:
        raise HTTPException(422, str(erro)) from None
    campos = ("arquivo", "indicativo", "dmr_id", "rx_hz", "tx_hz", "duplex", "cor_dmr")
    return {
        **{c: resumo[c] for c in campos},
        "modos": resumo["modos"],
        "redes": resumo["redes"],
        "porta_modem": resumo["porta_modem"],
        "sistema": ini.sistema(),
    }
