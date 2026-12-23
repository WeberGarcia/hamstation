# SPDX-License-Identifier: GPL-3.0-or-later
"""Módulo "aprs": estações APRS em volta da estação (Fase 5, entrega 5f).

Fica ligado ao APRS-IS só para leitura, com filtro de raio em volta do grid
da estação, e guarda a última posição de cada estação, objeto ou item, com
distância e rumo a partir da estação. Publica no tópico ``aprs.estacoes`` a
cada 2 segundos quando algo muda. Sem grid locator, aguarda o cadastro.

Nada é transmitido: o login usa a senha -1 (somente recepção).
"""

from __future__ import annotations

import asyncio
import contextlib
import math
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog

from hamstation.core.eventos import Mensagem
from hamstation.core.fontes import Fonte
from hamstation.core.geo import locator_para_coordenadas
from hamstation.modules.aprs import pacote
from hamstation.modules.aprs.conexao import ConexaoAprs, ErroAprs, linha_login
from hamstation.modules.aprs.preferencias import NOME_ARQUIVO, PreferenciasAprs, carregar
from hamstation.modules.base import Contexto, StationModule

log = structlog.get_logger("hamstation.aprs")

ID_FONTE = "aprs.is"
TOPICO = "aprs.estacoes"
HOST_PADRAO = "rotate.aprs2.net"
PORTA_PADRAO = 14580
MAXIMO_ESTACOES = 400
PUBLICAR_S = 2.0
#: Sem nenhuma linha (nem o comentário periódico) nesse tempo, reconecta.
SILENCIO_S = 90.0
ESPERA_MAXIMA_S = 300.0
CREDITO = "APRS-IS (aprs2.net), rede aberta de radioamadores; só recepção"
RAIO_TERRA_KM = 6371.0


def distancia_rumo(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, int]:
    """Distância (km, grande círculo) e rumo inicial (graus) de ``a`` até ``b``."""
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    d = 2 * math.asin(
        math.sqrt(
            math.sin((la2 - la1) / 2) ** 2
            + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
        )
    )
    y = math.sin(lo2 - lo1) * math.cos(la2)
    x = math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(lo2 - lo1)
    rumo = round(math.degrees(math.atan2(y, x))) % 360
    return round(d * RAIO_TERRA_KM, 1), rumo


class AprsModule(StationModule):
    nome = "aprs"
    descricao = "Estações APRS em volta da estação (APRS-IS, só recepção)"

    def __init__(
        self,
        host: str = HOST_PADRAO,
        porta: int = PORTA_PADRAO,
        relogio: Callable[[], datetime] = lambda: datetime.now(UTC),
        espera_inicial: float = 5.0,
        silencio_s: float = SILENCIO_S,
    ) -> None:
        self.host = host
        self.porta = porta
        self.relogio = relogio
        self.espera_inicial = espera_inicial
        self.silencio_s = silencio_s
        self.preferencias = PreferenciasAprs()
        self.local: tuple[float, float] | None = None
        self.estacoes: dict[str, dict[str, Any]] = {}
        self.recebidos = 0
        self.conectado = False
        self.servidor: str | None = None
        self.erro: str | None = None
        self._mtime: float | None = None
        self._mudou = True
        self._ultima_linha = 0.0

    # Preferências e configuração ------------------------------------------

    def reler_preferencias(self, contexto: Contexto) -> None:
        caminho = contexto.settings.data_dir / NOME_ARQUIVO
        mtime = caminho.stat().st_mtime if caminho.exists() else None
        if mtime == self._mtime:
            return
        self._mtime = mtime
        try:
            self.preferencias = carregar(contexto.settings.data_dir)
        except ValueError as erro:
            log.warning("aprs_preferencias_invalidas", erro=str(erro))
            return
        for chave in [k for k, e in self.estacoes.items() if not self._cabe(e)]:
            del self.estacoes[chave]
        self._mudou = True

    def _cabe(self, e: dict[str, Any]) -> bool:
        """Dentro do raio (o filtro mudou ou o servidor mandou algo de fora) e do tipo pedido."""
        if e["tipo"] != "estacao" and not self.preferencias.objetos:
            return False
        return e["distancia_km"] is None or e["distancia_km"] <= self.preferencias.raio_km

    def configuracao(self, contexto: Contexto) -> tuple | None:
        """O que define a conexão: muda, e a estação reconecta com o filtro novo."""
        grid = contexto.estacao.grid_locator
        indicativo = contexto.estacao.indicativo
        if not grid or not indicativo:
            return None
        lat, lon = locator_para_coordenadas(grid)
        return (indicativo.upper(), lat, lon, self.preferencias.raio_km)

    # Pacotes ---------------------------------------------------------------

    def receber(self, linha: str) -> pacote.Posicao | None:
        if linha.startswith("#"):
            return None
        self.recebidos += 1
        p = pacote.ler(linha)
        if p is None:
            return None
        if p.tipo != "estacao" and not self.preferencias.objetos:
            return None
        if not p.vivo:
            if self.estacoes.pop(p.chave, None) is not None:
                self._mudou = True
            return p
        agora = self.relogio()
        anterior = self.estacoes.get(p.chave)
        registro = p.como_dict()
        registro.pop("vivo", None)
        registro["chave"] = p.chave
        registro["hora"] = agora.isoformat()
        registro["pacotes"] = (anterior["pacotes"] if anterior else 0) + 1
        if self.local is not None:
            registro["distancia_km"], registro["rumo_graus"] = distancia_rumo(
                self.local, (p.lat, p.lon)
            )
        else:
            registro["distancia_km"] = registro["rumo_graus"] = None
        if not self._cabe(registro):
            return None
        # Mantém o último comentário quando o pacote novo vem sem.
        if anterior and not registro["comentario"]:
            registro["comentario"] = anterior["comentario"]
        self.estacoes.pop(p.chave, None)
        self.estacoes[p.chave] = registro
        while len(self.estacoes) > MAXIMO_ESTACOES:
            self.estacoes.pop(next(iter(self.estacoes)))
        self._mudou = True
        return p

    def limpar_antigas(self, agora: datetime) -> None:
        limite = (agora - timedelta(minutes=self.preferencias.janela_min)).isoformat()
        antigas = [k for k, e in self.estacoes.items() if e["hora"] < limite]
        for chave in antigas:
            del self.estacoes[chave]
        if antigas:
            self._mudou = True

    def resumo(self) -> dict[str, Any]:
        lista = sorted(self.estacoes.values(), key=lambda e: e["hora"], reverse=True)
        return {
            "conectado": self.conectado,
            "servidor": self.servidor,
            "erro": self.erro,
            "local": None if self.local is None else {"lat": self.local[0], "lon": self.local[1]},
            "raio_km": self.preferencias.raio_km,
            "janela_min": self.preferencias.janela_min,
            "recebidos": self.recebidos,
            "estacoes": lista,
            "atualizado_em": self.relogio().isoformat(),
            "fonte": "APRS-IS",
            "credito": CREDITO,
        }

    def publicar(self, contexto: Contexto) -> None:
        self._mudou = False
        contexto.barramento.publicar(Mensagem(topico=TOPICO, fonte="APRS-IS", dados=self.resumo()))

    # Laços -----------------------------------------------------------------

    async def _publicador(self, contexto: Contexto) -> None:
        while True:
            self.reler_preferencias(contexto)
            self.limpar_antigas(self.relogio())
            if self._mudou:
                self.publicar(contexto)
            await asyncio.sleep(PUBLICAR_S)

    async def sessao(self, contexto: Contexto, config: tuple) -> None:
        """Uma conexão: devolve quando a configuração muda; levanta erro se cair."""
        indicativo, lat, lon, raio = config
        conexao = ConexaoAprs(self.host, self.porta)
        try:
            await conexao.abrir(linha_login(indicativo, lat, lon, raio))
            self.conectado = True
            self.servidor = conexao.servidor
            self.erro = None
            self._mudou = True
            contexto.fontes.sucesso(ID_FONTE)
            log.info("aprs_conectado", servidor=conexao.servidor, raio_km=raio)
            while True:
                try:
                    linha = await conexao.ler_linha(PUBLICAR_S)
                except TimeoutError:
                    linha = None
                if linha is not None:
                    self._ultima_linha = time.monotonic()
                    self.receber(linha)
                elif time.monotonic() - self._ultima_linha > self.silencio_s:
                    raise ErroAprs(f"nenhum dado do APRS-IS em {int(self.silencio_s)} s")
                self.reler_preferencias(contexto)
                if self.configuracao(contexto) != config:
                    log.info("aprs_filtro_mudou")
                    return
        finally:
            self.conectado = False
            self._mudou = True
            await conexao.fechar()

    def registrar_fonte(self, contexto: Contexto) -> None:
        contexto.fontes.registrar(
            Fonte(
                id=ID_FONTE,
                nome="APRS-IS",
                modulo=self.nome,
                descricao="Posições APRS no raio escolhido em volta do grid (só recepção)",
                endereco=f"{self.host}:{self.porta}",
                intervalo_s=None,
            )
        )

    async def executar(self, contexto: Contexto) -> None:
        self.registrar_fonte(contexto)
        publicador = asyncio.create_task(self._publicador(contexto))
        espera = self.espera_inicial
        try:
            while True:
                self.reler_preferencias(contexto)
                config = self.configuracao(contexto)
                if config is None:
                    self.local = None
                    await asyncio.sleep(PUBLICAR_S)
                    continue
                if self.local != config[1:3]:
                    self.local = config[1:3]
                    self.estacoes.clear()
                self._ultima_linha = time.monotonic()
                inicio = time.monotonic()
                try:
                    await self.sessao(contexto, config)
                    espera = self.espera_inicial
                    continue
                except (ErroAprs, OSError, TimeoutError) as e:
                    self.erro = str(e) or e.__class__.__name__
                contexto.fontes.falha(ID_FONTE, self.erro)
                if time.monotonic() - inicio > 120:
                    espera = self.espera_inicial
                log.warning("aprs_desconectado", erro=self.erro, nova_tentativa_s=espera)
                await asyncio.sleep(espera)
                espera = min(ESPERA_MAXIMA_S, espera * 2)
        finally:
            publicador.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await publicador
