# SPDX-License-Identifier: GPL-3.0-or-later
"""Módulo "propagacao": índices solares e geomagnéticos reais (Fase 3).

Cada indicador vem de um arquivo público do NOAA SWPC, consultado no ritmo
em que o próprio NOAA atualiza (não adianta perguntar mais vezes). O tópico
``propagacao.solar`` leva todos os indicadores, cada um com a fonte, o
horário da medição e o horário em que foi obtido.

Sem internet, o módulo publica a última cópia guardada em disco, com o
horário original, e tenta de novo com espera progressiva.

Histórico (entrega 3b): os pontos de cada série vão para a tabela
``medicoes``, sempre com o horário da medição informado pelo NOAA. Ao
iniciar, o módulo recupera o último dia de raios X e de vento solar, para
os gráficos não começarem vazios depois de um desligamento.
"""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx2
import structlog

from hamstation.core.eventos import Mensagem
from hamstation.core.fontes import Fonte
from hamstation.core.geo import locator_para_coordenadas
from hamstation.core.historico import Agregacao, Serie
from hamstation.core.http import ClienteHTTP, ErroFonte
from hamstation.modules.base import Contexto, StationModule
from hamstation.modules.propagacao import hamqsl, noaa
from hamstation.modules.propagacao.alertas import AlertasSolares

log = structlog.get_logger("hamstation.propagacao")

URL_NOAA = "https://services.swpc.noaa.gov"
URL_HAMQSL = "https://www.hamqsl.com"


@dataclass(frozen=True)
class Coleta:
    id: str
    nome: str
    descricao: str
    caminhos: tuple[str, ...]
    intervalo: float
    #: Valores atuais para os cartões (None: a coleta só alimenta o histórico).
    ler: Callable[..., dict[str, Any]] | None = None
    #: Pontos para o histórico, por série.
    pontos: Callable[..., noaa.Pontos] | None = None
    #: Roda uma vez quando o módulo inicia (recuperação do último dia).
    so_no_inicio: bool = False
    #: O arquivo é texto (tabela ou XML), não JSON.
    texto: bool = False
    #: ``ler`` recebe também a posição da estação (latitude, longitude) ou None.
    usa_local: bool = False
    #: Servidor de origem: "noaa" ou "hamqsl".
    servidor: str = "noaa"
    fonte: str = noaa.FONTE


COLETAS: tuple[Coleta, ...] = (
    Coleta(
        "kp",
        "Índice Kp",
        "Atividade geomagnética planetária, a cada 3 horas (últimos 7 dias)",
        ("/products/noaa-planetary-k-index.json",),
        900,
        ler=noaa.ler_kp,
        pontos=noaa.pontos_kp,
    ),
    Coleta(
        "sfi",
        "Fluxo solar (SFI)",
        "Fluxo de rádio em 10,7 cm medido em Penticton",
        ("/products/summary/10cm-flux.json",),
        3600,
        ler=noaa.ler_f107,
    ),
    Coleta(
        "sfi_30d",
        "Fluxo solar, 30 dias",
        "Fluxo solar diário dos últimos 30 dias, para o histórico",
        ("/products/10cm-flux-30-day.json",),
        21600,
        pontos=noaa.pontos_sfi,
    ),
    Coleta(
        "escalas",
        "Escalas R, S e G",
        "Escalas de clima espacial do NOAA e a previsão para amanhã",
        ("/products/noaa-scales.json",),
        900,
        ler=noaa.ler_escalas,
    ),
    Coleta(
        "raiosx",
        "Raios X (GOES)",
        "Classe atual dos raios X e a última erupção solar",
        ("/json/goes/primary/xray-flares-latest.json",),
        300,
        ler=noaa.ler_raiosx,
    ),
    Coleta(
        "raiosx_6h",
        "Raios X, 6 horas",
        "Fluxo de raios X minuto a minuto (GOES), para o histórico",
        ("/json/goes/primary/xrays-6-hour.json",),
        600,
        pontos=noaa.pontos_raiosx,
    ),
    Coleta(
        "raiosx_1d",
        "Raios X, último dia",
        "Recupera o último dia de raios X quando a estação liga",
        ("/json/goes/primary/xrays-1-day.json",),
        math.inf,
        pontos=noaa.pontos_raiosx,
        so_no_inicio=True,
    ),
    Coleta(
        "vento",
        "Vento solar",
        "Campo magnético (Bt, Bz) e velocidade medidos no ponto L1",
        ("/products/summary/solar-wind-mag-field.json", "/products/summary/solar-wind-speed.json"),
        300,
        ler=noaa.ler_vento,
        pontos=noaa.pontos_vento_resumo,
    ),
    Coleta(
        "vento_1d",
        "Vento solar, último dia",
        "Recupera o último dia do vento solar (RTSW) quando a estação liga",
        ("/json/rtsw/rtsw_mag_1m.json", "/json/rtsw/rtsw_wind_1m.json"),
        math.inf,
        pontos=noaa.pontos_vento_rtsw,
        so_no_inicio=True,
    ),
    Coleta(
        "drap",
        "DRAP (absorção em HF)",
        "Maior frequência com absorção na região D, no mapa e no local da estação",
        ("/text/drap_global_frequencies.txt",),
        600,
        ler=noaa.ler_drap,
        texto=True,
        usa_local=True,
    ),
    Coleta(
        "bandas",
        "Condição das bandas",
        "HF por grupo de bandas (dia e noite) e VHF, calculadas por N0NBH",
        ("/solarxml.php",),
        3600,
        ler=hamqsl.ler_bandas,
        texto=True,
        servidor="hamqsl",
        fonte=hamqsl.FONTE,
    ),
    Coleta(
        "manchas",
        "Manchas solares",
        "Número de manchas solares do dia (SWPC)",
        ("/json/solar-cycle/swpc_observed_ssn.json",),
        21600,
        ler=noaa.ler_manchas,
        pontos=noaa.pontos_manchas,
    ),
)


def _serie(id_: str, nome: str, unidade: str, agregacao: Agregacao, dias: int, **extra) -> Serie:
    return Serie(id_, nome, unidade, "propagacao", noaa.FONTE, agregacao, dias, **extra)


#: Séries guardadas no histórico. As rápidas (minuto a minuto) ficam 30 dias;
#: as diárias e a cada 3 horas ficam 10 anos (cabem em poucos megabytes).
SERIES: tuple[Serie, ...] = (
    _serie("kp", "Índice Kp", "", Agregacao.MAXIMO, 3650),
    _serie("sfi", "Fluxo solar (SFI)", "sfu", Agregacao.MEDIA, 3650),
    _serie("manchas", "Manchas solares", "", Agregacao.MEDIA, 3650),
    _serie("raiosx", "Raios X (0,1 a 0,8 nm)", "W/m²", Agregacao.MAXIMO, 30, logaritmica=True),
    _serie("velocidade", "Velocidade do vento solar", "km/s", Agregacao.MEDIA, 30),
    _serie("bz", "Bz (GSM)", "nT", Agregacao.MINIMO, 30),
    _serie("bt", "Bt", "nT", Agregacao.MAXIMO, 30),
)

#: A recuperação do início é pulada se a série já tiver ponto mais novo que isto.
RECUPERAR_SE_FALTAR_S = 3600.0

#: Limpeza do que passou da retenção.
INTERVALO_LIMPEZA_S = 86400.0

#: Espera máxima entre tentativas depois de falhas seguidas.
ESPERA_MAXIMA = 900.0


class PropagacaoModule(StationModule):
    nome = "propagacao"
    descricao = "Índices solares e geomagnéticos do NOAA SWPC"

    def __init__(
        self,
        url_base: str | None = None,
        url_hamqsl: str | None = None,
        transporte: httpx2.AsyncBaseTransport | None = None,
        passo: float = 5.0,
    ) -> None:
        self.url_base = (url_base or URL_NOAA).rstrip("/")
        self.url_hamqsl = (url_hamqsl or URL_HAMQSL).rstrip("/")
        self.transporte = transporte
        self.passo = passo
        self.indicadores: dict[str, dict[str, Any]] = {}
        self._proxima: dict[str, float] = {}
        self._falhas: dict[str, int] = {}
        self._proxima_limpeza = 0.0
        self._recuperacao_avaliada = False
        #: Posição da estação pelo grid locator (None se não informado).
        self.local: tuple[float, float] | None = None
        self._alertas = AlertasSolares()

    def _fonte_id(self, coleta: Coleta) -> str:
        return f"propagacao.{coleta.id}"

    def registrar_fontes(self, contexto: Contexto) -> None:
        grid = contexto.estacao.grid_locator
        self.local = locator_para_coordenadas(grid) if grid else None
        for s in SERIES:
            contexto.historico.registrar(s)
        for c in COLETAS:
            if c.so_no_inicio:
                continue  # recuperação pontual: mesmo dado das coletas de 6 h e 5 min
            contexto.fontes.registrar(
                Fonte(
                    id=self._fonte_id(c),
                    nome=f"{c.nome} · {c.fonte}",
                    modulo=self.nome,
                    descricao=c.descricao,
                    endereco=", ".join(self._url(c, p) for p in c.caminhos),
                    intervalo_s=c.intervalo if math.isfinite(c.intervalo) else None,
                )
            )

    def _url(self, coleta: Coleta, caminho: str) -> str:
        base = self.url_hamqsl if coleta.servidor == "hamqsl" else self.url_base
        return base + caminho

    def _guardar(self, coleta: Coleta, valores: dict[str, Any], obtido_em: str) -> None:
        self.indicadores[coleta.id] = {
            **valores,
            "fonte": coleta.fonte,
            "obtido_em": obtido_em,
        }

    def carregar_cache(self, cliente: ClienteHTTP) -> None:
        """Mostra logo os últimos dados guardados, com o horário em que foram obtidos."""
        for c in COLETAS:
            if c.ler is None:
                continue
            guardados = [cliente.ler_cache(self._url(c, p)) for p in c.caminhos]
            if all(guardados):
                try:
                    dados = [g["dados"] for g in guardados]
                    valores = c.ler(*dados, local=self.local) if c.usa_local else c.ler(*dados)
                except ErroFonte:
                    continue
                self._guardar(c, valores, min(g["obtido_em"] for g in guardados))

    async def atualizar(self, contexto: Contexto, cliente: ClienteHTTP, coleta: Coleta) -> bool:
        try:
            respostas = [
                await cliente.obter_json(
                    self._url(coleta, p),
                    intervalo_minimo=0 if coleta.so_no_inicio else coleta.intervalo / 2,
                    guardar=coleta.ler is not None,
                    texto=coleta.texto,
                )
                for p in coleta.caminhos
            ]
            dados = [r.dados for r in respostas]
            if coleta.ler is None:
                valores = None
            elif coleta.usa_local:
                valores = coleta.ler(*dados, local=self.local)
            else:
                valores = coleta.ler(*dados)
            pontos = coleta.pontos(*dados) if coleta.pontos else {}
        except ErroFonte as erro:
            falhas = self._falhas.get(coleta.id, 0) + 1
            self._falhas[coleta.id] = falhas
            espera = min(coleta.intervalo, 30.0 * 2 ** (falhas - 1), ESPERA_MAXIMA)
            self._proxima[coleta.id] = time.monotonic() + espera
            if not coleta.so_no_inicio:
                contexto.fontes.falha(self._fonte_id(coleta), str(erro))
            log.warning("fonte_falhou", fonte=coleta.id, erro=str(erro), nova_tentativa_s=espera)
            return False
        self._falhas[coleta.id] = 0
        self._proxima[coleta.id] = time.monotonic() + coleta.intervalo
        if not coleta.so_no_inicio:
            contexto.fontes.sucesso(self._fonte_id(coleta))
        for serie, lista in pontos.items():
            contexto.historico.gravar(serie, lista)
        if valores is None:
            return False
        self._guardar(coleta, valores, min(r.obtido_em for r in respostas).isoformat())
        self._alertas.avaliar(contexto, coleta.id, valores)
        return True

    def _recuperacao_dispensavel(self, contexto: Contexto, coleta: Coleta) -> bool:
        """A recuperação do último dia só é útil se faltar dado recente."""
        if not coleta.so_no_inicio or coleta.pontos is None:
            return False
        series = {
            "raiosx_1d": ("raiosx",),
            "vento_1d": ("bt", "bz", "velocidade"),
        }.get(coleta.id, ())
        agora = time.time()
        for serie in series:
            ultimo = contexto.historico.ultimo(serie)
            if ultimo is None or agora - ultimo.timestamp() > RECUPERAR_SE_FALTAR_S:
                return False
        return bool(series)

    def publicar(self, contexto: Contexto) -> None:
        contexto.barramento.publicar(
            Mensagem(
                topico="propagacao.solar",
                fonte=f"{noaa.FONTE} e {hamqsl.FONTE}",
                dados={"indicadores": dict(self.indicadores)},
            )
        )

    async def ciclo(self, contexto: Contexto, cliente: ClienteHTTP) -> None:
        agora = time.monotonic()
        mudou = False
        if not self._recuperacao_avaliada:
            # Decide antes da primeira coleta, que já grava pontos recentes.
            self._recuperacao_avaliada = True
            for coleta in COLETAS:
                if self._recuperacao_dispensavel(contexto, coleta):
                    self._proxima[coleta.id] = math.inf
        for coleta in COLETAS:
            if self._proxima.get(coleta.id, 0.0) <= agora:
                mudou |= await self.atualizar(contexto, cliente, coleta)
        if mudou:
            self.publicar(contexto)
        if self._proxima_limpeza <= agora:
            self._proxima_limpeza = agora + INTERVALO_LIMPEZA_S
            apagados = contexto.historico.limpar()
            if apagados:
                log.info("historico_limpo", pontos=apagados)

    async def executar(self, contexto: Contexto) -> None:
        self.registrar_fontes(contexto)
        cliente = ClienteHTTP(contexto.settings.data_dir / "cache", transporte=self.transporte)
        try:
            self.carregar_cache(cliente)
            if self.indicadores:
                self.publicar(contexto)
            while True:
                await self.ciclo(contexto, cliente)
                await asyncio.sleep(self.passo)
        finally:
            await cliente.fechar()
