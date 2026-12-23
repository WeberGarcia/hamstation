# SPDX-License-Identifier: GPL-3.0-or-later
"""Módulo "satelites": passagens dos satélites de radioamador (Fase 5, entrega 5c).

* Elementos orbitais do CelesTrak (grupo "amateur", formato OMM em CSV), no
  máximo a cada 6 horas. O CelesTrak atualiza a cada 2 horas e pede que os
  programas não consultem mais que isso; depois de um erro o módulo espera
  pelo menos 15 minutos, como pede a política de uso.
* Passagens das próximas 24 horas sobre a estação (centro do grid locator),
  recalculadas quando chegam elementos novos, quando as preferências mudam
  e a cada hora.
* Posição de todos os satélites vista da estação a cada 10 segundos.
* Aviso (categoria "Satélites") antes de cada passagem de favorito.
* Frequências dos transmissores ativos (SatNOGS DB), uma vez por dia
  (entrega 5d), e o rastro no solo para o mapa.

Tópicos: ``satelites.passagens`` e ``satelites.posicoes``.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import httpx2
import structlog

from hamstation.core.alertas import Nivel
from hamstation.core.eventos import Mensagem
from hamstation.core.fontes import Fonte
from hamstation.core.geo import locator_para_coordenadas
from hamstation.core.http import ClienteHTTP, ErroFonte
from hamstation.modules.base import Contexto, StationModule
from hamstation.modules.satelites import orbitas, passagens, transmissores
from hamstation.modules.satelites.preferencias import NOME_ARQUIVO, PreferenciasSatelites, carregar

log = structlog.get_logger("hamstation.satelites")

URL_CELESTRAK = "https://celestrak.org"
URL_SATNOGS = "https://db.satnogs.org"
ID_FONTE_SATNOGS = "satelites.satnogs"
INTERVALO_SATNOGS_S = 24 * 3600.0
CAMINHO = "/NORAD/elements/gp.php?GROUP=amateur&FORMAT=csv"
ID_FONTE = "satelites.celestrak"
FONTE = "CelesTrak"
CREDITO = "Órbitas: CelesTrak (celestrak.org), propagação SGP4"
INTERVALO_S = 6 * 3600.0
ESPERA_ERRO_S = 900.0
RECALCULO_S = 3600.0
POSICOES_S = 10.0
JANELA_H = 24.0
#: Elementos mais velhos que isto deixam as posições imprecisas (aviso na tela).
IDADE_ELEMENTOS_VELHA = timedelta(days=7)
PONTOS_CARDEAIS = ("N", "NE", "L", "SE", "S", "SO", "O", "NO")


def ponto_cardeal(azimute: float) -> str:
    return PONTOS_CARDEAIS[round(azimute / 45) % 8]


class SatelitesModule(StationModule):
    nome = "satelites"
    descricao = "Passagens dos satélites de radioamador sobre a estação"

    def __init__(
        self,
        url_base: str | None = None,
        url_satnogs: str | None = None,
        transporte: httpx2.AsyncBaseTransport | None = None,
        passo: float = 2.0,
        relogio: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.url_base = (url_base or URL_CELESTRAK).rstrip("/")
        self.url_satnogs = (url_satnogs or URL_SATNOGS).rstrip("/")
        self.transmissores: dict[int, list[dict[str, Any]]] = {}
        self._proxima_satnogs = 0.0
        self._falhas_satnogs = 0
        self.transporte = transporte
        self.passo = passo
        self.relogio = relogio
        self.satelites: dict[int, orbitas.Satelite] = {}
        self.observador: orbitas.Observador | None = None
        self.obtido_em: str | None = None
        self.passagens: list[passagens.Passagem] = []
        self.preferencias = PreferenciasSatelites()
        self._mtime_preferencias: float | None = None
        self._proxima_consulta = 0.0
        self._falhas = 0
        self._recalcular = True
        self._ultimo_calculo = 0.0
        self._ultimas_posicoes = 0.0
        self._avisados: dict[str, datetime] = {}

    @property
    def url(self) -> str:
        return self.url_base + CAMINHO

    # Elementos -------------------------------------------------------------

    def usar(self, texto: str, obtido_em: str) -> None:
        self.satelites = {s.norad: s for s in orbitas.ler_csv(texto)}
        self.obtido_em = obtido_em
        self._recalcular = True

    async def atualizar(self, contexto: Contexto, cliente: ClienteHTTP) -> bool:
        try:
            resposta = await cliente.obter_json(self.url, intervalo_minimo=INTERVALO_S, texto=True)
            self.usar(resposta.dados, resposta.obtido_em.isoformat())
        except (ErroFonte, orbitas.ErroElementos) as erro:
            self._falhas += 1
            espera = min(INTERVALO_S, ESPERA_ERRO_S * 2 ** (self._falhas - 1))
            self._proxima_consulta = time.monotonic() + espera
            contexto.fontes.falha(ID_FONTE, str(erro))
            log.warning("celestrak_falhou", erro=str(erro), nova_tentativa_s=espera)
            return False
        self._falhas = 0
        self._proxima_consulta = time.monotonic() + INTERVALO_S
        contexto.fontes.sucesso(ID_FONTE)
        return True

    # Frequências (SatNOGS) -------------------------------------------------

    def usar_transmissores(self, dados: Any) -> None:
        self.transmissores = transmissores.ler_transmissores(dados)

    async def atualizar_satnogs(self, contexto: Contexto, cliente: ClienteHTTP) -> bool:
        try:
            resposta = await cliente.obter_json(
                self.url_satnogs + transmissores.CAMINHO, intervalo_minimo=INTERVALO_SATNOGS_S
            )
            self.usar_transmissores(resposta.dados)
        except (ErroFonte, transmissores.ErroTransmissores) as erro:
            self._falhas_satnogs += 1
            espera = min(INTERVALO_SATNOGS_S, ESPERA_ERRO_S * 2 ** (self._falhas_satnogs - 1))
            self._proxima_satnogs = time.monotonic() + espera
            contexto.fontes.falha(ID_FONTE_SATNOGS, str(erro))
            log.warning("satnogs_falhou", erro=str(erro), nova_tentativa_s=espera)
            return False
        self._falhas_satnogs = 0
        self._proxima_satnogs = time.monotonic() + INTERVALO_SATNOGS_S
        contexto.fontes.sucesso(ID_FONTE_SATNOGS)
        return True

    # Preferências ----------------------------------------------------------

    def reler_preferencias(self, contexto: Contexto) -> None:
        caminho = contexto.settings.data_dir / NOME_ARQUIVO
        mtime = caminho.stat().st_mtime if caminho.exists() else None
        if mtime == self._mtime_preferencias:
            return
        self._mtime_preferencias = mtime
        try:
            self.preferencias = carregar(contexto.settings.data_dir)
        except ValueError as erro:
            log.warning("satelites_preferencias_invalidas", erro=str(erro))
            return
        self._recalcular = True

    # Cálculos --------------------------------------------------------------

    def calcular_passagens(self, agora: datetime) -> list[passagens.Passagem]:
        assert self.observador is not None  # noqa: S101 - só chamado com a estação definida
        saida: list[passagens.Passagem] = []
        for sat in self.satelites.values():
            saida.extend(
                passagens.calcular(
                    self.observador,
                    sat,
                    agora,
                    JANELA_H,
                    self.preferencias.elevacao_minima,
                )
            )
        saida.sort(key=lambda p: p.aos)
        return saida

    def resumo_passagens(self, agora: datetime) -> dict[str, Any]:
        favoritos = set(self.preferencias.favoritos)
        epocas = [s.epoca for s in self.satelites.values()]
        return {
            "fonte": FONTE,
            "credito": CREDITO,
            "credito_frequencias": transmissores.CREDITO if self.transmissores else None,
            "obtido_em": self.obtido_em,
            "calculado_em": agora.isoformat(),
            "elementos_mais_antigos": min(epocas).isoformat() if epocas else None,
            "elevacao_minima": self.preferencias.elevacao_minima,
            "janela_h": JANELA_H,
            "satelites": [
                {
                    "norad": s.norad,
                    "nome": s.nome,
                    "favorito": s.norad in favoritos,
                    "periodo_min": round(s.periodo_min, 1),
                    "inclinacao": round(s.inclinacao, 1),
                    "epoca": s.epoca.isoformat(),
                    "elementos_velhos": agora - s.epoca > IDADE_ELEMENTOS_VELHA,
                    "modos": transmissores.modos(self.transmissores.get(s.norad, [])),
                }
                for s in self.satelites.values()
            ],
            "passagens": [
                {**p.como_dict(), "favorito": p.norad in favoritos} for p in self.passagens
            ],
        }

    def posicoes(self, agora: datetime) -> dict[str, Any]:
        assert self.observador is not None  # noqa: S101 - só chamado com a estação definida
        lista = []
        for sat in self.satelites.values():
            v = self.observador.visada(sat, agora)
            if v is None:
                continue
            lista.append(
                {
                    "norad": sat.norad,
                    "azimute": round(v.azimute, 1),
                    "elevacao": round(v.elevacao, 1),
                    "distancia_km": round(v.distancia_km),
                    "velocidade_radial_km_s": round(v.velocidade_radial_km_s, 3),
                    "latitude": round(v.latitude, 2),
                    "longitude": round(v.longitude, 2),
                    "altitude_km": round(v.altitude_km),
                }
            )
        return {"fonte": FONTE, "hora": agora.isoformat(), "satelites": lista}

    def trajeto(self, norad: int, aos: datetime, los: datetime) -> list[dict[str, float | str]]:
        sat = self.satelites.get(norad)
        if sat is None or self.observador is None:
            return []
        return passagens.trajeto(self.observador, sat, aos, los)

    def rastro(self, norad: int, inicio: datetime, minutos: int) -> list[dict[str, float | str]]:
        """Ponto sob o satélite a cada 30 s, para o mapa."""
        sat = self.satelites.get(norad)
        if sat is None or self.observador is None:
            return []
        saida: list[dict[str, float | str]] = []
        for t in orbitas.instantes(
            inicio, inicio + timedelta(minutes=minutos), timedelta(seconds=30)
        ):
            v = self.observador.visada(sat, t)
            if v is not None:
                saida.append(
                    {
                        "hora": t.isoformat(),
                        "latitude": round(v.latitude, 3),
                        "longitude": round(v.longitude, 3),
                    }
                )
        return saida

    # Avisos ----------------------------------------------------------------

    def avisar(self, contexto: Contexto, agora: datetime) -> None:
        minutos = self.preferencias.aviso_minutos
        if minutos <= 0:
            return
        favoritos = set(self.preferencias.favoritos)
        fuso = ZoneInfo(contexto.estacao.fuso_horario)
        for p in self.passagens:
            if p.norad not in favoritos or p.em_andamento:
                continue
            falta = p.aos - agora
            if not timedelta(0) < falta <= timedelta(minutes=minutos):
                continue
            chave = f"sat.{p.norad}.{p.aos:%Y%m%d%H%M}"
            if chave in self._avisados:
                continue
            self._avisados[chave] = p.los
            em = max(1, round(falta.total_seconds() / 60))
            contexto.alertas.disparar(
                categoria="satelites",
                nivel=Nivel.INFO,
                titulo=f"{p.nome} passa em {em} min",
                mensagem=(
                    f"Elevação máxima de {p.elevacao_max:.0f}° às "
                    f"{p.tca.astimezone(fuso):%H:%M}, de {ponto_cardeal(p.azimute_aos)} "
                    f"para {ponto_cardeal(p.azimute_los)}, "
                    f"{max(1, round(p.duracao_s / 60))} min de passagem."
                ),
                chave=chave,
                dados={"norad": p.norad, "aos": p.aos.isoformat()},
            )
        self._avisados = {c: fim for c, fim in self._avisados.items() if fim > agora}

    # Laço ------------------------------------------------------------------

    def registrar_fonte(self, contexto: Contexto, com_grid: bool) -> None:
        contexto.fontes.registrar(
            Fonte(
                id=ID_FONTE_SATNOGS,
                nome="Frequências dos satélites · SatNOGS DB",
                modulo=self.nome,
                descricao=(
                    "Transmissores ativos dos satélites de radioamador (CC BY-SA 4.0)"
                    if com_grid
                    else "Aguardando o grid locator no cadastro da estação"
                ),
                endereco=self.url_satnogs + transmissores.CAMINHO if com_grid else None,
                intervalo_s=INTERVALO_SATNOGS_S,
            )
        )
        contexto.fontes.registrar(
            Fonte(
                id=ID_FONTE,
                nome="Órbitas dos satélites · CelesTrak",
                modulo=self.nome,
                descricao=(
                    "Elementos orbitais do grupo de radioamador (formato OMM)"
                    if com_grid
                    else "Aguardando o grid locator no cadastro da estação"
                ),
                endereco=self.url if com_grid else None,
                intervalo_s=INTERVALO_S,
            )
        )

    def publicar_passagens(self, contexto: Contexto, agora: datetime) -> None:
        contexto.barramento.publicar(
            Mensagem(topico="satelites.passagens", fonte=FONTE, dados=self.resumo_passagens(agora))
        )

    async def executar(self, contexto: Contexto) -> None:
        grid = contexto.estacao.grid_locator
        self.registrar_fonte(contexto, bool(grid))
        if not grid:
            await asyncio.Event().wait()  # nada a fazer até o cadastro mudar (reinício)
            return
        self.observador = orbitas.Observador(*locator_para_coordenadas(grid))
        cliente = ClienteHTTP(contexto.settings.data_dir / "cache", transporte=self.transporte)
        try:
            guardado = cliente.ler_cache(self.url)
            if guardado:
                try:
                    self.usar(guardado["dados"], guardado["obtido_em"])
                except (orbitas.ErroElementos, KeyError, TypeError):
                    log.warning("celestrak_cache_invalido")
            while True:
                self.reler_preferencias(contexto)
                if self._proxima_consulta <= time.monotonic():
                    await self.atualizar(contexto, cliente)
                if (
                    self.satelites
                    and self._proxima_satnogs <= time.monotonic()
                    and await self.atualizar_satnogs(contexto, cliente)
                ):
                    self._recalcular = True
                if self.satelites:
                    agora = self.relogio()
                    if self._recalcular or time.monotonic() - self._ultimo_calculo >= RECALCULO_S:
                        self._recalcular = False
                        self._ultimo_calculo = time.monotonic()
                        self.passagens = await asyncio.to_thread(self.calcular_passagens, agora)
                        self.publicar_passagens(contexto, agora)
                    else:
                        # Passagens que já terminaram saem da lista.
                        restantes = [p for p in self.passagens if p.los > agora]
                        if len(restantes) != len(self.passagens):
                            self.passagens = restantes
                            self.publicar_passagens(contexto, agora)
                    if time.monotonic() - self._ultimas_posicoes >= POSICOES_S:
                        self._ultimas_posicoes = time.monotonic()
                        contexto.barramento.publicar(
                            Mensagem(
                                topico="satelites.posicoes",
                                fonte=FONTE,
                                dados=self.posicoes(agora),
                            )
                        )
                    self.avisar(contexto, agora)
                await asyncio.sleep(self.passo)
        finally:
            await cliente.fechar()
