# SPDX-License-Identifier: GPL-3.0-or-later
"""Módulo "clima": tempo local, previsão e proteção da estação (Fase 5).

* 5a: condições atuais e previsão do Open-Meteo, a cada 15 minutos.
* 5b: risco de raios e de vento forte calculado sobre a previsão (alertas
  de segurança) e os avisos oficiais do INMET que cobrem a estação, a cada
  30 minutos.

A posição vem do grid locator do cadastro da estação (centro do quadrado).
Sem grid, as fontes ficam aguardando e a página pede o grid. Sem internet, a
previsão guardada continua na tela com o horário em que foi obtida, e o
módulo tenta de novo com espera progressiva.

Tópicos: ``clima.previsao`` e ``clima.avisos``.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx2
import structlog

from hamstation.core.alertas import Nivel
from hamstation.core.eventos import Mensagem
from hamstation.core.fontes import Fonte
from hamstation.core.geo import locator_para_coordenadas
from hamstation.core.http import ClienteHTTP, ErroFonte
from hamstation.modules.base import Contexto, StationModule
from hamstation.modules.clima import inmet, openmeteo, protecao

log = structlog.get_logger("hamstation.clima")

URL_OPENMETEO = "https://api.open-meteo.com"
URL_INMET = "https://apiprevmet3.inmet.gov.br"
ID_FONTE = "clima.openmeteo"
ID_FONTE_INMET = "clima.inmet"
INTERVALO_S = 900.0
INTERVALO_INMET_S = 1800.0
ESPERA_MAXIMA_S = 900.0
NIVEL_INMET = {1: Nivel.INFO, 2: Nivel.ATENCAO, 3: Nivel.PERIGO}


class ClimaModule(StationModule):
    nome = "clima"
    descricao = "Tempo local, previsão e avisos meteorológicos"

    def __init__(
        self,
        url_base: str | None = None,
        url_inmet: str | None = None,
        transporte: httpx2.AsyncBaseTransport | None = None,
        passo: float = 5.0,
        relogio: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.url_base = (url_base or URL_OPENMETEO).rstrip("/")
        self.url_inmet = (url_inmet or URL_INMET).rstrip("/")
        self.transporte = transporte
        self.passo = passo
        self.relogio = relogio
        self.previsao: dict[str, Any] | None = None
        self.avisos: dict[str, Any] | None = None
        self.local: tuple[float, float] | None = None
        self._proxima: dict[str, float] = {}
        self._falhas: dict[str, int] = {}
        self._alertas = protecao.AlertasProtecao()
        self._avisados: set[str] = set()

    def url(self, contexto: Contexto) -> str | None:
        grid = contexto.estacao.grid_locator
        if not grid:
            return None
        lat, lon = locator_para_coordenadas(grid)
        caminho = openmeteo.caminho_previsao(lat, lon, contexto.estacao.fuso_horario)
        return self.url_base + caminho

    # Publicação ------------------------------------------------------------

    def publicar(self, contexto: Contexto) -> None:
        if self.previsao is None:
            return
        contexto.barramento.publicar(
            Mensagem(topico="clima.previsao", fonte=openmeteo.FONTE, dados=dict(self.previsao))
        )

    def publicar_avisos(self, contexto: Contexto) -> None:
        if self.avisos is None:
            return
        contexto.barramento.publicar(
            Mensagem(topico="clima.avisos", fonte=inmet.FONTE, dados=dict(self.avisos))
        )

    # Open-Meteo ------------------------------------------------------------

    def _usar(self, contexto: Contexto, dados: Any, obtido_em: str) -> None:
        previsao = openmeteo.ler_previsao(dados, self.relogio(), contexto.estacao.fuso_horario)
        previsao["obtido_em"] = obtido_em
        previsao["protecao"] = protecao.avaliar(
            previsao, self.relogio(), contexto.estacao.fuso_horario
        )
        self.previsao = previsao

    def _falhou(self, contexto: Contexto, fonte: str, intervalo: float, erro: Exception) -> None:
        falhas = self._falhas.get(fonte, 0) + 1
        self._falhas[fonte] = falhas
        espera = min(intervalo, 30.0 * 2 ** (falhas - 1), ESPERA_MAXIMA_S)
        self._proxima[fonte] = time.monotonic() + espera
        contexto.fontes.falha(fonte, str(erro))
        log.warning("clima_falhou", fonte=fonte, erro=str(erro), nova_tentativa_s=espera)

    def _deu_certo(self, contexto: Contexto, fonte: str, intervalo: float) -> None:
        self._falhas[fonte] = 0
        self._proxima[fonte] = time.monotonic() + intervalo
        contexto.fontes.sucesso(fonte)

    async def atualizar(self, contexto: Contexto, cliente: ClienteHTTP, url: str) -> bool:
        try:
            resposta = await cliente.obter_json(url, intervalo_minimo=INTERVALO_S / 2)
            self._usar(contexto, resposta.dados, resposta.obtido_em.isoformat())
        except ErroFonte as erro:
            self._falhou(contexto, ID_FONTE, INTERVALO_S, erro)
            return False
        self._deu_certo(contexto, ID_FONTE, INTERVALO_S)
        if self.previsao is not None:
            self._alertas.avaliar(contexto, self.previsao, self.relogio())
        return True

    # INMET -----------------------------------------------------------------

    def _alertar_avisos(self, contexto: Contexto, avisos: list[dict[str, Any]]) -> None:
        """Cada aviso novo que cobre a estação vira um alerta, uma vez."""
        atuais = {f"inmet.{a['id']}": a for a in avisos}
        for chave, a in atuais.items():
            quando = "em vigor" if a["em_vigor"] else "previsto"
            inicio = (
                datetime.fromisoformat(a["inicio"]).strftime("%d/%m %H:%M") if a["inicio"] else ""
            )
            fim = datetime.fromisoformat(a["fim"]).strftime("%d/%m %H:%M")
            risco = a["riscos"][0] if a["riscos"] else ""
            contexto.alertas.condicao(
                chave,
                True,
                categoria="clima",
                nivel=NIVEL_INMET.get(a["grau"], Nivel.INFO),
                titulo=f"INMET: {a['evento']} ({a['severidade']})",
                mensagem=(
                    f"Aviso {quando} para a sua região"
                    f"{f', de {inicio}' if inicio else ''} até {fim} (Brasília). {risco}"
                ).strip(),
                dados={"link": a["link"], "id": a["id"]},
            )
        for chave in self._avisados - atuais.keys():
            contexto.alertas.condicao(
                chave, False, categoria="clima", nivel=Nivel.INFO, titulo="", mensagem=""
            )
        self._avisados = set(atuais)

    async def atualizar_inmet(self, contexto: Contexto, cliente: ClienteHTTP) -> bool:
        if self.local is None:
            return False
        try:
            resposta = await cliente.obter_json(
                self.url_inmet + inmet.CAMINHO,
                intervalo_minimo=INTERVALO_INMET_S / 2,
                guardar=False,
            )
            lat, lon = self.local
            avisos = inmet.ler_avisos(resposta.dados, lat, lon, self.relogio())
        except ErroFonte as erro:
            self._falhou(contexto, ID_FONTE_INMET, INTERVALO_INMET_S, erro)
            return False
        self._deu_certo(contexto, ID_FONTE_INMET, INTERVALO_INMET_S)
        self.avisos = {
            "fonte": inmet.FONTE,
            "credito": "Avisos meteorológicos: INMET (avisos.inmet.gov.br)",
            "obtido_em": resposta.obtido_em.isoformat(),
            "avisos": avisos,
        }
        self._alertar_avisos(contexto, avisos)
        return True

    # Laço ------------------------------------------------------------------

    def registrar_fontes(self, contexto: Contexto, url: str | None) -> None:
        sem_grid = "Aguardando o grid locator no cadastro da estação"
        contexto.fontes.registrar(
            Fonte(
                id=ID_FONTE,
                nome="Tempo local · Open-Meteo",
                modulo=self.nome,
                descricao=(
                    "Condições atuais e previsão de 7 dias no grid da estação (CC BY 4.0)"
                    if url
                    else sem_grid
                ),
                endereco=url,
                intervalo_s=INTERVALO_S,
            )
        )
        contexto.fontes.registrar(
            Fonte(
                id=ID_FONTE_INMET,
                nome="Avisos meteorológicos · INMET",
                modulo=self.nome,
                descricao=("Avisos oficiais cuja área cobre a estação" if url else sem_grid),
                endereco=self.url_inmet + inmet.CAMINHO if url else None,
                intervalo_s=INTERVALO_INMET_S,
            )
        )

    async def executar(self, contexto: Contexto) -> None:
        url = self.url(contexto)
        self.registrar_fontes(contexto, url)
        if url is None:
            await asyncio.Event().wait()  # nada a fazer até o cadastro mudar (reinício)
            return
        grid = contexto.estacao.grid_locator
        self.local = locator_para_coordenadas(grid) if grid else None
        cliente = ClienteHTTP(contexto.settings.data_dir / "cache", transporte=self.transporte)
        try:
            guardado = cliente.ler_cache(url)
            if guardado:
                try:
                    self._usar(contexto, guardado["dados"], guardado["obtido_em"])
                    self.publicar(contexto)
                except (ErroFonte, KeyError):
                    log.warning("clima_cache_invalido")
            while True:
                agora = time.monotonic()
                if self._proxima.get(ID_FONTE, 0.0) <= agora and await self.atualizar(
                    contexto, cliente, url
                ):
                    self.publicar(contexto)
                if self._proxima.get(ID_FONTE_INMET, 0.0) <= agora and await self.atualizar_inmet(
                    contexto, cliente
                ):
                    self.publicar_avisos(contexto)
                await asyncio.sleep(self.passo)
        finally:
            await cliente.fechar()
