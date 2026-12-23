# SPDX-License-Identifier: GPL-3.0-or-later
"""Ponto de entrada do HamStation Hub."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from hamstation import __version__
from hamstation.api.acesso import router as router_acesso
from hamstation.api.alertas import router as router_alertas
from hamstation.api.aprs import router as router_aprs
from hamstation.api.dx import router as router_dx
from hamstation.api.estacao import router as router_estacao
from hamstation.api.geral import router as router_geral
from hamstation.api.historico import router as router_historico
from hamstation.api.hotspot import router as router_hotspot
from hamstation.api.redes import router as router_redes
from hamstation.api.satelites import router as router_satelites
from hamstation.api.tela import router as router_tela
from hamstation.api.ws import router as router_ws
from hamstation.core.acesso import Acesso
from hamstation.core.alertas import MotorAlertas
from hamstation.core.auditoria import RegistroAuditoria
from hamstation.core.config import Settings, carregar_estacao
from hamstation.core.db import criar_engine, criar_sessoes, migrar
from hamstation.core.eventos import Barramento
from hamstation.core.fontes import RegistroFontes
from hamstation.core.historico import Historico
from hamstation.core.rede import ConferirHost, HostsPermitidos
from hamstation.core.supervisor import Supervisor
from hamstation.core.tela import Tela
from hamstation.modules.aprs import AprsModule
from hamstation.modules.base import Contexto, StationModule
from hamstation.modules.clima import ClimaModule
from hamstation.modules.dx import DxModule
from hamstation.modules.dx.arquivo import ArquivoSpots
from hamstation.modules.mmdvm import MmdvmModule
from hamstation.modules.mmdvm.servicos import ControleSimulado, ControleSystemd
from hamstation.modules.mmdvm.transmissao import Transmissao
from hamstation.modules.propagacao import PropagacaoModule
from hamstation.modules.redes import RedesModule
from hamstation.modules.satelites import SatelitesModule
from hamstation.modules.system import SystemModule


def modulos_padrao(settings: Settings) -> list[StationModule]:
    modulos: list[StationModule] = [
        SystemModule(),
        PropagacaoModule(url_base=settings.noaa_url, url_hamqsl=settings.hamqsl_url),
        ClimaModule(url_base=settings.openmeteo_url, url_inmet=settings.inmet_url),
        SatelitesModule(url_base=settings.celestrak_url, url_satnogs=settings.satnogs_url),
    ]
    if settings.brandmeister_ativo:
        modulos.append(
            RedesModule(url_lh=settings.brandmeister_lh_url, url_api=settings.brandmeister_api_url)
        )
    if settings.aprs_ativo:
        modulos.append(AprsModule(settings.aprs_host, settings.aprs_porta))
    if settings.mmdvm_ativo:
        modulos.append(
            MmdvmModule(
                arquivo_ini=settings.mmdvm_ini,
                pasta_log=settings.mmdvm_log_dir,
                prefixo_log=settings.mmdvm_log_prefixo,
                demo=settings.demo,
            )
        )
    if settings.dxcluster_ativo:
        modulos.append(
            DxModule(
                settings.dxcluster_host,
                settings.dxcluster_porta,
                url_cty=settings.cty_url,
                comandos=[c.strip() for c in settings.dxcluster_comandos.split(";") if c.strip()],
                skimmers_todos_continentes=settings.dx_skimmers_todos_continentes,
            )
        )
    return modulos


#: A limpeza da auditoria roda ao iniciar e depois uma vez por dia (ADR 0009).
INTERVALO_LIMPEZA_AUDITORIA_S = 24 * 3600


async def manter_auditoria(auditoria: RegistroAuditoria, dias: int) -> None:
    while True:
        try:
            await asyncio.to_thread(auditoria.limpar, dias)
        except Exception:  # a limpeza nunca derruba o servidor; tenta de novo amanhã
            structlog.get_logger("hamstation").exception("auditoria_falha_limpeza")
        await asyncio.sleep(INTERVALO_LIMPEZA_AUDITORIA_S)


def create_app(
    settings: Settings | None = None, modulos: list[StationModule] | None = None
) -> FastAPI:
    """Cria a aplicação. ``settings`` e ``modulos`` podem ser trocados nos testes."""
    settings = settings or Settings()
    estacao = carregar_estacao(settings.data_dir)
    barramento = Barramento(demo=settings.demo)
    fontes = RegistroFontes(barramento)
    # O banco é criado ou atualizado automaticamente até a migração mais nova.
    engine = criar_engine(settings.data_dir)
    migrar(engine)
    sessoes = criar_sessoes(engine)
    alertas = MotorAlertas(barramento, sessoes, settings.data_dir, estacao.fuso_horario)
    historico = Historico(sessoes, demo=settings.demo)
    # Hotspot: no modo DEMONSTRAÇÃO, o adaptador simulado (nada real é parado ou iniciado).
    controle_hotspot = (
        ControleSimulado() if settings.demo else ControleSystemd(settings.mmdvm_servicos)
    )
    supervisor = Supervisor(
        modulos if modulos is not None else modulos_padrao(settings),
        Contexto(
            barramento=barramento,
            settings=settings,
            estacao=estacao,
            fontes=fontes,
            alertas=alertas,
            historico=historico,
            sessoes=sessoes,
            controle_hotspot=controle_hotspot,
        ),
    )

    @asynccontextmanager
    async def ciclo_de_vida(app_: FastAPI) -> AsyncIterator[None]:
        supervisor.iniciar()
        limpeza = asyncio.create_task(
            manter_auditoria(app_.state.auditoria, settings.auditoria_dias), name="auditoria"
        )
        try:
            yield
        finally:
            limpeza.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await limpeza
            await supervisor.parar()

    app = FastAPI(
        title="HamStation Hub",
        version=__version__,
        description="Plataforma livre para estações de radioamador (GPL-3.0-or-later).",
        license_info={"name": "GPL-3.0-or-later", "identifier": "GPL-3.0-or-later"},
        lifespan=ciclo_de_vida,
    )
    # Contra DNS rebinding: só aceita os nomes da própria estação no Host (ADR 0006).
    app.add_middleware(
        ConferirHost,
        permitidos=HostsPermitidos(settings.hosts_permitidos.split(",")),
    )
    app.state.settings = settings
    app.state.estacao = estacao
    app.state.barramento = barramento
    app.state.supervisor = supervisor
    app.state.fontes = fontes
    app.state.alertas = alertas
    app.state.historico = historico
    app.state.spots = ArquivoSpots(sessoes, demo=settings.demo)
    app.state.tela = Tela(settings.backlight_dir)
    app.state.engine = engine
    app.state.acesso = Acesso(sessoes, settings.rede_local)
    app.state.auditoria = RegistroAuditoria(sessoes)
    app.state.transmissao = Transmissao(settings.data_dir)
    app.state.controle_hotspot = controle_hotspot
    app.state.sessoes = sessoes
    app.include_router(router_geral)
    app.include_router(router_alertas)
    app.include_router(router_tela)
    app.include_router(router_historico)
    app.include_router(router_dx)
    app.include_router(router_satelites)
    app.include_router(router_redes)
    app.include_router(router_aprs)
    app.include_router(router_acesso)
    app.include_router(router_hotspot)
    app.include_router(router_estacao)
    app.include_router(router_ws)
    # A interface (build do Svelte) é servida pelo próprio backend, sem Node no Pi.
    # Montada por último, para não esconder as rotas /api e /ws.
    if (settings.frontend_dir / "index.html").is_file():
        app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="interface")
    else:
        structlog.get_logger("hamstation").warning(
            "interface_nao_compilada", pasta=str(settings.frontend_dir)
        )
    return app


def run() -> None:
    """Inicia o servidor com os parâmetros do ``.env`` (comando ``hamstation``)."""
    import uvicorn

    settings = Settings()
    configurar_logs_e_avisar(settings)
    uvicorn.run(
        create_app(settings),
        host=settings.host,
        port=settings.port,
        log_config=None,
        access_log=False,
    )


def configurar_logs_e_avisar(settings: Settings) -> None:
    from hamstation.core.logs import configurar_logs

    configurar_logs(settings.log_level.value, settings.log_dir)
    log = structlog.get_logger("hamstation")
    log.info("iniciando", versao=__version__, host=settings.host, porta=settings.port)
    if settings.host not in ("127.0.0.1", "localhost", "::1"):
        log.warning("acesso_pela_rede_liberado", host=settings.host)
    if settings.demo:
        log.warning("modo_demonstracao_ativo")


if __name__ == "__main__":
    run()
