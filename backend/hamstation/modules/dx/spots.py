# SPDX-License-Identifier: GPL-3.0-or-later
"""Leitura dos spots do DX Cluster e classificação por banda e modo.

Uma linha de spot segue o formato clássico dos clusters (DXSpider,
AR-Cluster, CC Cluster):

    DX de PY1XX:     14025.0  K1ABC        CW 599 tnx               1234Z GG87

O texto vem de terceiros pela internet: cada campo é validado e cortado
num tamanho máximo antes de ir para o banco ou para a tela.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import Any

LINHA_SPOT = re.compile(
    r"^DX de\s+(?P<spotter>[A-Z0-9/]{3,20})(?:-\d{1,2})?(?P<skimmer>-?#)?:?\s+"
    r"(?P<khz>\d{3,8}(?:\.\d{1,3})?)\s+"
    r"(?P<indicativo>[A-Z0-9/]{3,20})\s*"
    r"(?P<comentario>.*?)\s*"
    r"(?P<hora>[0-2]\d[0-5]\d)Z"
    r"(?:\s+(?P<locator>[A-R]{2}\d{2}(?:[A-X]{2})?))?\s*$",
    re.IGNORECASE,
)
SINAL = re.compile(r"(?<![\w.])([+-]?\d{1,2})\s*dB\b", re.IGNORECASE)
VELOCIDADE = re.compile(r"\b(\d{1,2})\s*WPM\b", re.IGNORECASE)
CONTROLE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
TAMANHO_COMENTARIO = 60

#: Faixas de radioamador em kHz (limites do IARU, Região 2).
FAIXAS: list[tuple[str, float, float]] = [
    ("160m", 1800, 2000),
    ("80m", 3500, 4000),
    ("60m", 5330, 5410),
    ("40m", 7000, 7300),
    ("30m", 10100, 10150),
    ("20m", 14000, 14350),
    ("17m", 18068, 18168),
    ("15m", 21000, 21450),
    ("12m", 24890, 24990),
    ("10m", 28000, 29700),
    ("6m", 50000, 54000),
    ("4m", 70000, 70500),
    ("2m", 144000, 148000),
    ("1,25m", 222000, 225000),
    ("70cm", 420000, 450000),
    ("23cm", 1240000, 1300000),
]

#: Frequências de discagem do FT8 e do FT4 (kHz).
FT8 = [1840, 3573, 5357, 7074, 10136, 14074, 18100, 21074, 24915, 28074, 50313, 144174]
FT4 = [3575.5, 7047.5, 10140, 14080, 18104, 21140, 24919, 28180, 50318, 144170]

#: Acima destes limites (kHz) a faixa é de fonia; abaixo, CW e digitais.
INICIO_FONIA = {
    "160m": 1843,
    "80m": 3600,
    "40m": 7125,
    "20m": 14150,
    "17m": 18110,
    "15m": 21200,
    "12m": 24930,
    "10m": 28300,
    "6m": 50100,
    "2m": 144100,
}

MODOS_NO_COMENTARIO = [
    ("FT8", "FT8"),
    ("FT4", "FT4"),
    ("RTTY", "RTTY"),
    ("PSK", "PSK"),
    ("JT65", "JT65"),
    ("MSK144", "MSK144"),
    ("Q65", "Q65"),
    ("SSTV", "SSTV"),
    ("CW", "CW"),
    ("SSB", "SSB"),
    ("USB", "SSB"),
    ("LSB", "SSB"),
    ("FM", "FM"),
    ("AM", "AM"),
]


@dataclass(frozen=True)
class Spot:
    hora: datetime
    khz: float
    indicativo: str
    spotter: str
    comentario: str
    faixa: str | None
    modo: str | None
    #: True quando o modo veio do plano de bandas, e não do comentário.
    modo_estimado: bool
    locator_spotter: str | None
    #: Preenchidos pelo cty.dat (AD1C) quando ele está disponível.
    pais: str | None = None
    continente: str | None = None
    zona_cq: int | None = None
    zona_itu: int | None = None
    continente_spotter: str | None = None
    #: Spot automático de um skimmer (Reverse Beacon Network ou parecido).
    skimmer: bool = False
    snr_db: int | None = None
    wpm: int | None = None
    #: Posição aproximada do DX: o centro da entidade DXCC no cty.dat.
    lat: float | None = None
    lon: float | None = None

    def como_dict(self) -> dict[str, Any]:
        dados = asdict(self)
        dados["hora"] = self.hora.isoformat()
        return dados


def faixa_de(khz: float) -> str | None:
    for nome, inicio, fim in FAIXAS:
        if inicio <= khz <= fim:
            return nome
    return None


def modo_de(khz: float, comentario: str, faixa: str | None) -> tuple[str | None, bool]:
    palavras = set(re.findall(r"[A-Z0-9]+", comentario.upper()))
    for palavra, modo in MODOS_NO_COMENTARIO:
        if palavra in palavras:
            return modo, False
    if any(abs(khz - f) <= 3 for f in FT8):
        return "FT8", True
    if any(abs(khz - f) <= 1.5 for f in FT4):
        return "FT4", True
    if faixa in INICIO_FONIA:
        return ("SSB" if khz >= INICIO_FONIA[faixa] else "CW"), True
    if faixa in ("30m",):
        return "CW", True
    return None, True


def ler_spot(linha: str, agora: datetime) -> Spot | None:
    """Converte uma linha do cluster em spot; devolve None se não for um spot."""
    limpa = CONTROLE.sub("", linha).strip()
    m = LINHA_SPOT.match(limpa)
    if not m:
        return None
    khz = float(m["khz"])
    if not 100 <= khz <= 300_000_000:
        return None
    hh, mm = int(m["hora"][:2]), int(m["hora"][2:])
    if hh > 23:
        return None
    hora = agora.replace(hour=hh, minute=mm, second=0, microsecond=0)
    # Spot das 23h59 lido às 00h01: é do dia anterior.
    if hora - agora > timedelta(minutes=10):
        hora -= timedelta(days=1)
    comentario = " ".join(m["comentario"].split())[:TAMANHO_COMENTARIO]
    faixa = faixa_de(khz)
    modo, estimado = modo_de(khz, comentario, faixa)
    sinal = SINAL.search(comentario)
    velocidade = VELOCIDADE.search(comentario)
    return Spot(
        hora=hora,
        khz=khz,
        indicativo=m["indicativo"].upper(),
        spotter=m["spotter"].upper(),
        comentario=comentario,
        faixa=faixa,
        modo=modo,
        modo_estimado=estimado,
        locator_spotter=m["locator"].upper() if m["locator"] else None,
        skimmer=bool(m["skimmer"]),
        snr_db=int(sinal[1]) if sinal else None,
        wpm=int(velocidade[1]) if velocidade else None,
    )


def mesmo_indicativo(indicativo: str, meu: str) -> bool:
    """PY2TESTE, PY2TESTE/P e CT/PY2TESTE são o mesmo operador."""
    return meu.upper() in indicativo.upper().split("/")
