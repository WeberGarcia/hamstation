# SPDX-License-Identifier: GPL-3.0-or-later
"""Módulo "redes": últimos ouvidos das redes digitais pela internet (Fase 5).

Entrega 5e: BrandMeister. A estação fica ligada ao servidor público de
últimos ouvidos, guarda as chamadas de voz que interessam (país, talkgroups
e indicativos escolhidos) e publica a cada 2 segundos, quando algo muda:

* quem está no ar agora;
* as últimas 150 chamadas terminadas;
* a atividade por talkgroup na última hora.

Só escuta: nada é transmitido para a rede. Sem internet, tenta de novo com
espera progressiva (até 5 minutos). Tópico: ``redes.brandmeister``.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import ssl
import time
from collections import OrderedDict
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx2
import structlog
import websockets

from hamstation.core.eventos import Mensagem
from hamstation.core.fontes import Fonte
from hamstation.core.http import ClienteHTTP, ErroFonte
from hamstation.modules.base import Contexto, StationModule
from hamstation.modules.redes import brandmeister
from hamstation.modules.redes.preferencias import NOME_ARQUIVO, PreferenciasRedes, carregar

log = structlog.get_logger("hamstation.redes")

ID_FONTE = "redes.brandmeister"
URL_API = "https://api.brandmeister.network"
CAMINHO_TALKGROUPS = "/v2/talkgroup"
INTERVALO_TALKGROUPS_S = 24 * 3600.0
MAXIMO_OUVIDOS = 150
PUBLICAR_S = 2.0
#: Sessão sem fim depois disto é dada como perdida (a mensagem de fim não veio).
SESSAO_PERDIDA = timedelta(minutes=5)
ESPERA_MAXIMA_S = 300.0


class RedesModule(StationModule):
    nome = "redes"
    descricao = "Últimos ouvidos das redes digitais (BrandMeister)"

    def __init__(
        self,
        url_lh: str | None = None,
        url_api: str | None = None,
        ssl_contexto: ssl.SSLContext | None = None,
        transporte: httpx2.AsyncBaseTransport | None = None,
        relogio: Callable[[], datetime] = lambda: datetime.now(UTC),
        espera_inicial: float = 5.0,
    ) -> None:
        self.url_lh = url_lh or brandmeister.URL_PADRAO
        self.url_api = (url_api or URL_API).rstrip("/")
        self.ssl_contexto = ssl_contexto
        self.transporte = transporte
        self.relogio = relogio
        self.espera_inicial = espera_inicial
        self.preferencias = PreferenciasRedes()
        self.nomes_tg: dict[int, str] = {}
        self.no_ar: dict[str, brandmeister.Chamada] = {}
        self.ouvidos: OrderedDict[str, brandmeister.Chamada] = OrderedDict()
        self.recebidas = 0
        self.conectado = False
        self.conectado_em: str | None = None
        self._mtime: float | None = None
        self._mudou = True
        self._proxima_tg = 0.0

    # Preferências ----------------------------------------------------------

    def reler_preferencias(self, contexto: Contexto) -> None:
        caminho = contexto.settings.data_dir / NOME_ARQUIVO
        mtime = caminho.stat().st_mtime if caminho.exists() else None
        if mtime == self._mtime:
            return
        self._mtime = mtime
        try:
            self.preferencias = carregar(contexto.settings.data_dir)
        except ValueError as erro:
            log.warning("redes_preferencias_invalidas", erro=str(erro))
            return
        # O filtro mudou: o que já estava guardado e não interessa mais sai.
        p = self.preferencias
        for d in (self.no_ar, self.ouvidos):
            for chave in [
                k for k, c in d.items() if not p.interessa(c.dmr_id, c.talkgroup, c.indicativo)
            ]:
                del d[chave]
        self._mudou = True

    # Chamadas --------------------------------------------------------------

    def receber(self, dados: dict[str, Any]) -> None:
        """Uma mensagem da BrandMeister (já decodificada)."""
        self.recebidas += 1
        c = brandmeister.ler_chamada(dados, self.nomes_tg)
        if c is None or not c.sessao:
            return
        if not self.preferencias.interessa(c.dmr_id, c.talkgroup, c.indicativo):
            return
        if c.evento == "Session-Stop":
            anterior = self.no_ar.pop(c.sessao, None) or self.ouvidos.get(c.sessao)
            if anterior is not None:
                # A rede às vezes manda o fim duas vezes, uma delas sem o indicativo.
                c = _juntar(anterior, c)
            self.ouvidos.pop(c.sessao, None)
            self.ouvidos[c.sessao] = c
            while len(self.ouvidos) > MAXIMO_OUVIDOS:
                self.ouvidos.popitem(last=False)
        else:
            anterior = self.no_ar.get(c.sessao)
            self.no_ar[c.sessao] = _juntar(anterior, c) if anterior else c
        self._mudou = True

    def limpar_perdidas(self, agora: datetime) -> None:
        for chave in [k for k, c in self.no_ar.items() if agora - c.inicio > SESSAO_PERDIDA]:
            del self.no_ar[chave]
            self._mudou = True

    def atividade(self, agora: datetime) -> list[dict[str, Any]]:
        """Talkgroups com mais tempo de fala na última hora."""
        limite = agora - timedelta(hours=1)
        soma: dict[int, dict[str, Any]] = {}
        for c in self.ouvidos.values():
            if c.inicio < limite or not c.grupo:
                continue
            item = soma.setdefault(
                c.talkgroup,
                {"talkgroup": c.talkgroup, "nome": c.nome_talkgroup, "chamadas": 0, "segundos": 0},
            )
            item["chamadas"] += 1
            item["segundos"] += round(c.duracao_s or 0)
            item["nome"] = item["nome"] or c.nome_talkgroup
        return sorted(soma.values(), key=lambda x: -x["segundos"])[:8]

    def resumo(self, agora: datetime) -> dict[str, Any]:
        return {
            "fonte": brandmeister.FONTE,
            "credito": brandmeister.CREDITO,
            "conectado": self.conectado,
            "conectado_em": self.conectado_em,
            "recebidas": self.recebidas,
            "filtro": self.preferencias.model_dump(),
            "no_ar": [c.como_dict() for c in sorted(self.no_ar.values(), key=lambda c: c.inicio)],
            "ouvidos": [c.como_dict() for c in reversed(self.ouvidos.values())],
            "atividade": self.atividade(agora),
        }

    def publicar(self, contexto: Contexto) -> None:
        self._mudou = False
        contexto.barramento.publicar(
            Mensagem(
                topico="redes.brandmeister",
                fonte=brandmeister.FONTE,
                dados=self.resumo(self.relogio()),
            )
        )

    # Rede ------------------------------------------------------------------

    async def atualizar_talkgroups(self, contexto: Contexto, cliente: ClienteHTTP) -> None:
        try:
            resposta = await cliente.obter_json(
                self.url_api + CAMINHO_TALKGROUPS, intervalo_minimo=INTERVALO_TALKGROUPS_S
            )
        except ErroFonte as erro:
            log.warning("brandmeister_talkgroups_falhou", erro=str(erro))
            self._proxima_tg = time.monotonic() + 900
            return
        self.nomes_tg = brandmeister.ler_talkgroups(resposta.dados)
        self._proxima_tg = time.monotonic() + INTERVALO_TALKGROUPS_S

    async def escutar(self, contexto: Contexto) -> None:
        """Uma conexão: devolve quando ela cai (ou levanta o erro da conexão)."""
        extras: dict[str, Any] = {}
        if self.ssl_contexto is not None:
            extras["ssl"] = self.ssl_contexto
        async with websockets.connect(
            self.url_lh, open_timeout=20, ping_interval=None, **extras
        ) as ws:
            abertura = await asyncio.wait_for(ws.recv(), 20)
            if not isinstance(abertura, str) or not abertura.startswith("0"):
                raise ConnectionError("a BrandMeister não abriu a sessão Socket.IO")
            info = json.loads(abertura[1:])
            silencio = (info.get("pingInterval", 25000) + info.get("pingTimeout", 20000)) / 1000
            await ws.send("40")
            await ws.send('42["join","everything"]')
            self.conectado = True
            self.conectado_em = self.relogio().isoformat()
            self._mudou = True
            contexto.fontes.sucesso(ID_FONTE)
            log.info("brandmeister_conectado")
            while True:
                pacote = await asyncio.wait_for(ws.recv(), silencio + 5)
                if not isinstance(pacote, str):
                    continue
                if pacote == "2":
                    await ws.send("3")
                elif pacote.startswith("1"):
                    return  # o servidor fechou a sessão
                else:
                    dados = brandmeister.ler_pacote(pacote)
                    if dados is not None:
                        self.receber(dados)

    async def _publicador(self, contexto: Contexto) -> None:
        while True:
            self.reler_preferencias(contexto)
            self.limpar_perdidas(self.relogio())
            if self._mudou:
                self.publicar(contexto)
            await asyncio.sleep(PUBLICAR_S)

    def registrar_fonte(self, contexto: Contexto) -> None:
        contexto.fontes.registrar(
            Fonte(
                id=ID_FONTE,
                nome="Últimos ouvidos · BrandMeister",
                modulo=self.nome,
                descricao="Chamadas de voz da rede ao vivo (só leitura), filtradas na estação",
                endereco=self.url_lh.split("?")[0],
                intervalo_s=None,
            )
        )

    async def executar(self, contexto: Contexto) -> None:
        self.registrar_fonte(contexto)
        cliente = ClienteHTTP(contexto.settings.data_dir / "cache", transporte=self.transporte)
        publicador = asyncio.create_task(self._publicador(contexto))
        espera = self.espera_inicial
        try:
            while True:
                if self._proxima_tg <= time.monotonic():
                    await self.atualizar_talkgroups(contexto, cliente)
                inicio = time.monotonic()
                try:
                    await self.escutar(contexto)
                    erro = "conexão encerrada pela BrandMeister"
                except (OSError, TimeoutError, ValueError, websockets.WebSocketException) as e:
                    erro = str(e) or e.__class__.__name__
                self.conectado = False
                self._mudou = True
                contexto.fontes.falha(ID_FONTE, erro)
                # Uma conexão que durou bastante zera a espera.
                if time.monotonic() - inicio > 120:
                    espera = self.espera_inicial
                log.warning("brandmeister_desconectado", erro=erro, nova_tentativa_s=espera)
                await asyncio.sleep(espera)
                espera = min(ESPERA_MAXIMA_S, espera * 2)
        finally:
            publicador.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await publicador
            await cliente.fechar()


def _juntar(antes: brandmeister.Chamada, depois: brandmeister.Chamada) -> brandmeister.Chamada:
    """A mensagem nova, completando o que veio vazio com a anterior."""
    return brandmeister.Chamada(
        sessao=depois.sessao,
        evento=depois.evento,
        indicativo=depois.indicativo or antes.indicativo,
        nome=depois.nome or antes.nome,
        dmr_id=depois.dmr_id or antes.dmr_id,
        talkgroup=depois.talkgroup or antes.talkgroup,
        nome_talkgroup=depois.nome_talkgroup or antes.nome_talkgroup,
        grupo=depois.grupo,
        inicio=min(antes.inicio, depois.inicio),
        fim=max(filter(None, (antes.fim, depois.fim)), default=None),
        master=depois.master or antes.master,
        via=depois.via or antes.via,
        perda_pct=depois.perda_pct if depois.perda_pct is not None else antes.perda_pct,
    )
