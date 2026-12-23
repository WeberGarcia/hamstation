# SPDX-License-Identifier: GPL-3.0-or-later
"""Primeira configuração e edição do cadastro da estação (R13, R5; ADR 0008).

Uma instalação nova não sai no nome de ninguém: sem ``estacao.json``, a tela
mostra o assistente de primeira configuração. Ele só funciona **na própria
estação** (loopback), como a criação do primeiro administrador: ninguém pela
rede configura uma estação antes do dono. Depois, só o administrador edita o
cadastro, pela rede local, com login e CSRF. Tudo vai para a auditoria (só os
nomes dos campos que mudaram, não os valores).

O cadastro novo vale na hora, sem reiniciar o serviço: o objeto da estação é
atualizado no lugar e os módulos são reiniciados pelo supervisor (o DX Cluster
e o APRS-IS reconectam com o indicativo novo).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from hamstation.api.acesso import (
    Credenciais,
    EstadoAcesso,
    _entrar,
    exigir,
    na_estacao,
    origem,
    sessao_atual,
)
from hamstation.core import cidades
from hamstation.core.acesso import Acesso, ErroAcesso
from hamstation.core.auditoria import RegistroAuditoria
from hamstation.core.config import StationConfig, estacao_configurada, salvar_estacao

router = APIRouter(prefix="/api/v1/estacao", tags=["estacao"])


class Cadastro(StationConfig):
    """O que o assistente e a edição pedem: operador, indicativo e cidade são obrigatórios."""

    operador: str = Field(min_length=2, max_length=60)  # type: ignore[assignment]
    indicativo: str = Field(min_length=3, max_length=10)  # type: ignore[assignment]
    cidade: str = Field(min_length=2, max_length=80)  # type: ignore[assignment]


class PrimeiraConfiguracao(BaseModel):
    estacao: Cadastro
    #: Obrigatório quando ainda não há administrador; ignorado se já houver.
    administrador: Credenciais | None = None


class Resultado(BaseModel):
    estacao: StationConfig
    acesso: EstadoAcesso | None = None


def _auditoria(request: Request) -> RegistroAuditoria:
    return request.app.state.auditoria


async def _aplicar(request: Request, novo: StationConfig) -> list[str]:
    """Grava, troca o cadastro em uso e reinicia os módulos. Devolve os campos que mudaram."""
    app = request.app
    atual: StationConfig = app.state.estacao
    mudou = [c for c in StationConfig.model_fields if getattr(atual, c) != getattr(novo, c)]
    salvar_estacao(app.state.settings.data_dir, novo)
    for campo in StationConfig.model_fields:
        setattr(atual, campo, getattr(novo, campo))
    app.state.alertas.trocar_fuso(atual.fuso_horario)
    supervisor = app.state.supervisor
    await supervisor.parar()
    supervisor.iniciar()
    return mudou


@router.post(
    "/primeira-configuracao",
    response_model=Resultado,
    summary="Cadastrar a estação e o administrador (só na própria estação)",
)
async def primeira_configuracao(
    request: Request, response: Response, dados: PrimeiraConfiguracao
) -> Resultado:
    acesso: Acesso = request.app.state.acesso
    endereco = origem(request)
    motivo, status = None, 403
    if estacao_configurada(request.app.state.settings.data_dir):
        motivo, status = "a estação já está configurada: edite o cadastro em Configurações", 409
    elif not na_estacao(request):
        motivo = "a primeira configuração só pode ser feita na tela da própria estação"
    if motivo:
        _auditoria(request).registrar(
            "configurar_estacao", "recusado", usuario=None, origem=endereco, motivo=motivo
        )
        raise HTTPException(status, motivo)

    estado_acesso = None
    if acesso.existe_administrador():
        sessao = exigir(request, "administrador", acao="configurar_estacao")
        usuario = sessao.usuario
    else:
        if dados.administrador is None:
            raise HTTPException(422, "informe o usuário e a senha do administrador")
        try:
            acesso.criar_usuario(
                dados.administrador.nome, dados.administrador.senha, "administrador"
            )
        except ErroAcesso as erro:
            raise HTTPException(erro.status, erro.motivo) from None
        usuario = dados.administrador.nome
        _auditoria(request).registrar("criar_administrador", "ok", usuario=usuario, origem=endereco)
        estado_acesso = _entrar(request, response, usuario, dados.administrador.senha)

    novo = StationConfig.model_validate(dados.estacao.model_dump())
    await _aplicar(request, novo)
    _auditoria(request).registrar("configurar_estacao", "ok", usuario=usuario, origem=endereco)
    return Resultado(estacao=request.app.state.estacao, acesso=estado_acesso)


@router.put("", response_model=Resultado, summary="Editar o cadastro da estação (administrador)")
async def editar(request: Request, dados: Cadastro) -> Resultado:
    sessao = exigir(request, "administrador", acao="editar_estacao")
    novo = StationConfig.model_validate(dados.model_dump())
    mudou = await _aplicar(request, novo)
    _auditoria(request).registrar(
        "editar_estacao",
        "ok",
        usuario=sessao.usuario,
        origem=origem(request),
        detalhes={"campos": mudou},
    )
    return Resultado(estacao=request.app.state.estacao)


@router.get("/cidades", summary="Buscar cidade (nome, estado, fuso e grid locator)")
async def buscar_cidades(
    request: Request, nome: str = Query(min_length=2, max_length=80)
) -> list[dict[str, Any]]:
    """Na primeira configuração (na própria estação) ou para o administrador."""
    configurada = estacao_configurada(request.app.state.settings.data_dir)
    if configurada or not na_estacao(request):
        sessao = sessao_atual(request)
        if sessao is None or not sessao.pode("administrador"):
            raise HTTPException(403, "só o administrador busca cidades")
    try:
        encontradas = await cidades.buscar(
            request.app.state.settings.geocodificacao_url,
            nome,
            getattr(request.app.state, "transporte_geocodificacao", None),
        )
    except cidades.ErroBusca as erro:
        raise HTTPException(502, str(erro)) from None
    return [c.como_dict() for c in encontradas]
