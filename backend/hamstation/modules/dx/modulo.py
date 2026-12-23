# SPDX-License-Identifier: GPL-3.0-or-later
"""Módulo DX: mantém a conexão com o DX Cluster e distribui os spots.

Cada spot ganha o país (entidade DXCC), o continente e as zonas CQ e ITU do
indicativo, e o continente de quem o enviou, pelo cty.dat de AD1C. O arquivo
é baixado pela estação, guardado em cache e conferido uma vez por semana.

Cada spot recebido é publicado em ``dx.spot`` e guardado no banco em lotes.
O estado da conexão sai em ``dx.estado``. Se o cluster cair ou ficar mudo,
o módulo reconecta sozinho com espera progressiva (5 s até 5 min), sem
depender do supervisor.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import httpx2
import structlog

from hamstation.core.eventos import Mensagem
from hamstation.core.fontes import Fonte
from hamstation.core.http import ClienteHTTP, ErroFonte
from hamstation.modules.base import Contexto, StationModule
from hamstation.modules.dx.arquivo import ArquivoSpots
from hamstation.modules.dx.cluster import ConexaoCluster, ErroCluster
from hamstation.modules.dx.paises import ErroCty, Paises
from hamstation.modules.dx.procurados import VigiaDx
from hamstation.modules.dx.spots import Spot, ler_spot, mesmo_indicativo

log = structlog.get_logger("hamstation.dx")

ID_FONTE = "dx.cluster"
ID_FONTE_CTY = "dx.cty"
URL_CTY = "https://www.country-files.com/cty/cty.dat"
#: O AD1C atualiza o arquivo poucas vezes por mês.
INTERVALO_CTY_S = 7 * 24 * 3600
ESPERA_CTY_ERRO_S = 3600
#: Na partida, o cluster espera no máximo isto pelo cty.dat.
ESPERA_CTY_INICIAL_S = 30.0
INTERVALO_LIMPEZA_S = 24 * 3600
#: Marca a fonte como ativa no máximo uma vez por minuto (a página Fontes não precisa de mais).
INTERVALO_SUCESSO_S = 60.0


class DxModule(StationModule):
    nome = "dx"
    descricao = "DX Monitor: spots do DX Cluster"

    def __init__(
        self,
        host: str,
        porta: int,
        *,
        espera_inicial: float = 5.0,
        espera_maxima: float = 300.0,
        ociosidade: float = 900.0,
        passo_gravacao: float = 5.0,
        relogio: Callable[[], datetime] = lambda: datetime.now(UTC),
        url_cty: str | None = None,
        transporte: httpx2.AsyncBaseTransport | None = None,
        comandos: list[str] | None = None,
        skimmers_todos_continentes: bool = False,
    ) -> None:
        self.comandos = list(comandos or [])
        self.skimmers_todos_continentes = skimmers_todos_continentes
        self.descartados_skimmer = 0
        self.host = host
        self.url_cty = url_cty
        self.transporte = transporte
        self.paises: Paises | None = None
        #: Criado na primeira vez que um spot chega (precisa da pasta de dados).
        self.vigia: VigiaDx | None = None
        #: Liberado depois da primeira tentativa de carregar o cty.dat, para os
        #: primeiros spots já chegarem com o país.
        self._cty_pronto = asyncio.Event()
        self.porta = porta
        self.espera_inicial = espera_inicial
        self.espera_maxima = espera_maxima
        self.ociosidade = ociosidade
        self.passo_gravacao = passo_gravacao
        self.relogio = relogio
        self._pendentes: list[tuple[Spot, str]] = []
        self._ultima_gravacao = 0.0
        self._ultimo_sucesso = 0.0
        self._proxima_limpeza = 0.0
        self.estado: dict[str, Any] = {
            "conectado": False,
            "endereco": f"{host}:{porta}",
            "conectado_desde": None,
            "ultimo_spot_em": None,
            "erro": None,
            "paises": None,
            "versao_cty": None,
        }

    @property
    def origem(self) -> str:
        return f"DX Cluster {self.host}"

    def _publicar_estado(self, contexto: Contexto) -> None:
        contexto.barramento.publicar(
            Mensagem(topico="dx.estado", fonte=self.origem, dados=dict(self.estado))
        )

    def _gravar(self, arquivo: ArquivoSpots, forcar: bool = False) -> None:
        agora = time.monotonic()
        cedo = agora - self._ultima_gravacao < self.passo_gravacao
        if not self._pendentes or (cedo and not forcar):
            return
        lote, self._pendentes = self._pendentes, []
        self._ultima_gravacao = agora
        try:
            arquivo.gravar(lote)
        except Exception:  # o banco nunca derruba a conexão com o cluster
            log.exception("dx_falha_gravacao", spots=len(lote))

    def classificar(self, spot: Spot) -> Spot:
        if self.paises is None:
            return spot
        dx = self.paises.procurar(spot.indicativo)
        de = self.paises.procurar(spot.spotter)
        return replace(
            spot,
            pais=dx.nome if dx else None,
            continente=dx.continente if dx else None,
            zona_cq=dx.zona_cq if dx else None,
            zona_itu=dx.zona_itu if dx else None,
            continente_spotter=de.continente if de else None,
            lat=dx.lat if dx else None,
            lon=dx.lon if dx else None,
        )

    def interessa(self, spot: Spot, indicativo: str | None) -> bool:
        """Skimmers geram muitos spots: guarda os do seu continente e todos do seu indicativo."""
        if not spot.skimmer or self.skimmers_todos_continentes:
            return True
        if indicativo and mesmo_indicativo(spot.indicativo, indicativo):
            return True
        meu = self.paises.procurar(indicativo) if self.paises and indicativo else None
        if meu is None or spot.continente_spotter is None:
            return True  # sem o cty.dat não dá para saber: não descarta
        return spot.continente_spotter == meu.continente

    def receber(self, contexto: Contexto, arquivo: ArquivoSpots, linha: str) -> Spot | None:
        spot = ler_spot(linha, self.relogio())
        if spot is None:
            return None
        spot = self.classificar(spot)
        if not self.interessa(spot, contexto.estacao.indicativo):
            self.descartados_skimmer += 1
            return None
        self._pendentes.append((spot, self.origem))
        self.estado["ultimo_spot_em"] = self.relogio().isoformat()
        contexto.barramento.publicar(
            Mensagem(topico="dx.spot", fonte=self.origem, dados=spot.como_dict())
        )
        self._avisar(contexto, spot)
        agora = time.monotonic()
        if agora - self._ultimo_sucesso >= INTERVALO_SUCESSO_S:
            self._ultimo_sucesso = agora
            contexto.fontes.sucesso(ID_FONTE)
        self._gravar(arquivo)
        return spot

    def _avisar(self, contexto: Contexto, spot: Spot) -> None:
        """Indicativos e países procurados e "fui spotado" viram alertas."""
        try:
            if self.vigia is None:
                self.vigia = VigiaDx(contexto.settings.data_dir, self.relogio)
            for alerta in self.vigia.avaliar(spot, contexto.estacao.indicativo):
                contexto.alertas.disparar(**alerta)
        except Exception:  # um alerta nunca derruba a conexão com o cluster
            log.exception("dx_falha_alerta", indicativo=spot.indicativo)

    async def sessao(self, contexto: Contexto, arquivo: ArquivoSpots) -> None:
        """Uma conexão completa: abre, entra e lê até cair ou ficar muda."""
        if not contexto.estacao.indicativo:
            # O cluster pede login pelo indicativo: sem cadastro, não conecta (R13).
            raise ErroCluster(
                "aguardando o cadastro da estação (indicativo) para entrar no cluster"
            )
        conexao = ConexaoCluster(self.host, self.porta, contexto.estacao.indicativo)
        try:
            await conexao.abrir()
            await conexao.entrar()
            for comando in self.comandos:
                await conexao.enviar(comando)
            self.estado.update(
                conectado=True, conectado_desde=self.relogio().isoformat(), erro=None
            )
            self._publicar_estado(contexto)
            contexto.fontes.sucesso(ID_FONTE)
            self._ultimo_sucesso = time.monotonic()
            log.info("dx_conectado", endereco=self.estado["endereco"])
            mudo = 0.0
            while True:
                try:
                    linha = await conexao.ler_linha(self.passo_gravacao)
                except TimeoutError:
                    self._gravar(arquivo, forcar=True)
                    mudo += self.passo_gravacao
                    if mudo >= self.ociosidade:
                        raise ErroCluster(
                            f"nenhum dado do cluster em {int(self.ociosidade)} s"
                        ) from None
                    continue
                mudo = 0.0
                self.receber(contexto, arquivo, linha)
        finally:
            self._gravar(arquivo, forcar=True)
            await conexao.fechar()

    def _usar_cty(self, contexto: Contexto, texto: str) -> None:
        self.paises = Paises.ler(texto)
        self.estado.update(paises=len(self.paises), versao_cty=self.paises.versao)
        self._publicar_estado(contexto)
        log.info("dx_cty_carregado", entidades=len(self.paises), versao=self.paises.versao)

    async def manter_cty(self, contexto: Contexto) -> None:
        """Carrega o cty.dat do cache e confere se há versão nova toda semana."""
        if not self.url_cty:
            self._cty_pronto.set()
            return
        contexto.fontes.registrar(
            Fonte(
                id=ID_FONTE_CTY,
                nome="Países (cty.dat, AD1C)",
                modulo=self.nome,
                descricao="Entidade DXCC, continente e zonas de cada indicativo",
                endereco=self.url_cty,
                intervalo_s=INTERVALO_CTY_S,
            )
        )
        cliente = ClienteHTTP(contexto.settings.data_dir / "cache", transporte=self.transporte)
        try:
            guardado = cliente.ler_cache(self.url_cty)
            if guardado:
                try:
                    self._usar_cty(contexto, guardado["dados"])
                except (ErroCty, KeyError, TypeError):
                    log.warning("dx_cty_cache_invalido")
                else:
                    self._cty_pronto.set()
            while True:
                espera = INTERVALO_CTY_S
                try:
                    resposta = await cliente.obter_json(
                        self.url_cty, intervalo_minimo=0, texto=True
                    )
                    if not resposta.do_cache or self.paises is None:
                        self._usar_cty(contexto, resposta.dados)
                    contexto.fontes.sucesso(ID_FONTE_CTY)
                except (ErroFonte, ErroCty) as erro:
                    contexto.fontes.falha(ID_FONTE_CTY, str(erro))
                    log.warning("dx_cty_falhou", erro=str(erro))
                    espera = ESPERA_CTY_ERRO_S
                self._cty_pronto.set()
                await asyncio.sleep(espera)
        finally:
            await cliente.fechar()

    async def executar(self, contexto: Contexto) -> None:
        async with asyncio.TaskGroup() as grupo:
            grupo.create_task(self.manter_cty(contexto))
            grupo.create_task(self.manter_cluster(contexto))

    async def manter_cluster(self, contexto: Contexto) -> None:
        if contexto.sessoes is None:
            raise RuntimeError("o módulo DX precisa do banco")
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(self._cty_pronto.wait(), ESPERA_CTY_INICIAL_S)
        arquivo = ArquivoSpots(contexto.sessoes, demo=contexto.settings.demo)
        contexto.fontes.registrar(
            Fonte(
                id=ID_FONTE,
                nome=f"DX Cluster ({self.host})",
                modulo=self.nome,
                descricao="Spots de DX por telnet, com login pelo indicativo da estação",
                endereco=f"telnet://{self.host}:{self.porta}",
            )
        )
        self._publicar_estado(contexto)
        tentativa = 0
        while True:
            agora = time.monotonic()
            if self._proxima_limpeza <= agora:
                self._proxima_limpeza = agora + INTERVALO_LIMPEZA_S
                apagados = arquivo.limpar()
                if apagados:
                    log.info("dx_spots_limpos", spots=apagados)
            try:
                await self.sessao(contexto, arquivo)
            except (ErroCluster, OSError, TimeoutError) as erro:
                mensagem = str(erro) or erro.__class__.__name__
                if self.estado["conectado"]:
                    tentativa = 0
                contexto.fontes.falha(ID_FONTE, mensagem)
                self.estado.update(conectado=False, conectado_desde=None, erro=mensagem)
                self._publicar_estado(contexto)
                log.warning("dx_desconectado", erro=mensagem)
            espera = min(self.espera_maxima, self.espera_inicial * 2**tentativa)
            tentativa += 1
            await asyncio.sleep(espera)
