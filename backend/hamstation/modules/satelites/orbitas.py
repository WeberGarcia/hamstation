# SPDX-License-Identifier: GPL-3.0-or-later
"""Órbitas dos satélites: elementos do CelesTrak e posição vista da estação.

Os elementos vêm no formato OMM (CSV) do CelesTrak, grupo "amateur". O TLE
clássico deixou de ser servido em 2026, quando acabaram os números de
catálogo de 5 dígitos, por isso o leitor usa o CSV e aceita números maiores.

A propagação é a SGP4 (biblioteca ``sgp4``, MIT). A posição sai no
referencial TEME e é girada pelo tempo sideral de Greenwich para coordenadas
terrestres; o movimento do polo é ignorado (erro de poucos metros, sem efeito
em azimute e elevação para apontar uma antena).
"""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sgp4.api import WGS72, Satrec, jday
from sgp4.propagation import gstime

#: Elipsoide WGS84 para a posição da estação e o ponto sob o satélite.
RAIO_EQUATORIAL_KM = 6378.137
ACHATAMENTO = 1 / 298.257223563
EXCENTRICIDADE2 = ACHATAMENTO * (2 - ACHATAMENTO)
#: Maior número de catálogo que a SGP4 aceita (codificação Alpha-5). O número
#: só identifica o satélite; a órbita não depende dele.
MAIOR_SATNUM = 339_999
_CAMPOS = (
    "OBJECT_NAME",
    "OBJECT_ID",
    "EPOCH",
    "MEAN_MOTION",
    "ECCENTRICITY",
    "INCLINATION",
    "RA_OF_ASC_NODE",
    "ARG_OF_PERICENTER",
    "MEAN_ANOMALY",
    "NORAD_CAT_ID",
    "BSTAR",
    "MEAN_MOTION_DOT",
    "MEAN_MOTION_DDOT",
)
_EPOCA_SGP4 = datetime(1949, 12, 31, tzinfo=UTC)


class ErroElementos(ValueError):
    """O arquivo de elementos não está no formato esperado."""


@dataclass(frozen=True)
class Satelite:
    norad: int
    nome: str
    designador: str
    epoca: datetime
    #: Voltas por dia.
    movimento_medio: float
    inclinacao: float
    satrec: Satrec

    @property
    def periodo_min(self) -> float:
        return 1440.0 / self.movimento_medio


@dataclass(frozen=True)
class Visada:
    """Posição do satélite num instante, vista da estação."""

    azimute: float
    elevacao: float
    distancia_km: float
    #: Positiva quando o satélite se afasta (Doppler para baixo).
    velocidade_radial_km_s: float
    latitude: float
    longitude: float
    altitude_km: float


def _data(texto: str) -> datetime:
    return datetime.fromisoformat(texto).replace(tzinfo=UTC)


def criar(linha: dict[str, str]) -> Satelite:
    """Satélite a partir de uma linha OMM (nomes de campo do CCSDS)."""
    try:
        epoca = _data(linha["EPOCH"])
        norad = int(linha["NORAD_CAT_ID"])
        movimento = float(linha["MEAN_MOTION"])
        inclinacao = float(linha["INCLINATION"])
        graus = math.pi / 180
        sat = Satrec()
        sat.sgp4init(
            WGS72,
            "i",
            norad if norad <= MAIOR_SATNUM else 0,
            (epoca - _EPOCA_SGP4).total_seconds() / 86400.0,
            float(linha["BSTAR"]),
            float(linha["MEAN_MOTION_DOT"]) / (1440.0 * 1440.0 / (2 * math.pi)),
            float(linha["MEAN_MOTION_DDOT"]) / (1440.0**3 / (2 * math.pi)),
            float(linha["ECCENTRICITY"]),
            float(linha["ARG_OF_PERICENTER"]) * graus,
            inclinacao * graus,
            float(linha["MEAN_ANOMALY"]) * graus,
            movimento / 720.0 * math.pi,
            float(linha["RA_OF_ASC_NODE"]) * graus,
        )
    except (KeyError, ValueError, TypeError) as erro:
        raise ErroElementos(f"linha de elementos inválida: {erro}") from erro
    if movimento <= 0:
        raise ErroElementos("movimento médio inválido")
    return Satelite(
        norad=norad,
        nome=linha["OBJECT_NAME"].strip(),
        designador=linha.get("OBJECT_ID", "").strip(),
        epoca=epoca,
        movimento_medio=movimento,
        inclinacao=inclinacao,
        satrec=sat,
    )


def ler_csv(texto: str) -> list[Satelite]:
    """Satélites do CSV OMM do CelesTrak. Linhas com erro são puladas."""
    leitor = csv.DictReader(io.StringIO(texto))
    if leitor.fieldnames is None or not set(_CAMPOS) <= set(leitor.fieldnames):
        raise ErroElementos("o CSV não tem as colunas do formato OMM")
    satelites: dict[int, Satelite] = {}
    for linha in leitor:
        try:
            sat = criar(linha)
        except ErroElementos:
            continue
        satelites[sat.norad] = sat
    if not satelites:
        raise ErroElementos("nenhum satélite válido no arquivo")
    return sorted(satelites.values(), key=lambda s: s.nome)


# Geometria ------------------------------------------------------------------


def estacao_ecef(lat: float, lon: float, altitude_km: float = 0.0) -> tuple[float, float, float]:
    fi, la = math.radians(lat), math.radians(lon)
    n = RAIO_EQUATORIAL_KM / math.sqrt(1 - EXCENTRICIDADE2 * math.sin(fi) ** 2)
    return (
        (n + altitude_km) * math.cos(fi) * math.cos(la),
        (n + altitude_km) * math.cos(fi) * math.sin(la),
        (n * (1 - EXCENTRICIDADE2) + altitude_km) * math.sin(fi),
    )


def _geodetica(x: float, y: float, z: float) -> tuple[float, float, float]:
    lon = math.atan2(y, x)
    p = math.hypot(x, y)
    lat = math.atan2(z, p * (1 - EXCENTRICIDADE2))
    altitude = 0.0
    for _ in range(5):
        n = RAIO_EQUATORIAL_KM / math.sqrt(1 - EXCENTRICIDADE2 * math.sin(lat) ** 2)
        altitude = p / math.cos(lat) - n
        lat = math.atan2(z, p * (1 - EXCENTRICIDADE2 * n / (n + altitude)))
    return math.degrees(lat), math.degrees(lon), altitude


class Observador:
    """Estação em terra: calcula a visada de qualquer satélite num instante."""

    def __init__(self, lat: float, lon: float, altitude_km: float = 0.0) -> None:
        self.lat = lat
        self.lon = lon
        self.posicao = estacao_ecef(lat, lon, altitude_km)
        fi, la = math.radians(lat), math.radians(lon)
        self._sen_fi, self._cos_fi = math.sin(fi), math.cos(fi)
        self._sen_la, self._cos_la = math.sin(la), math.cos(la)

    def visada(self, sat: Satelite, instante: datetime) -> Visada | None:
        """None quando a SGP4 não consegue propagar (órbita decaída, por exemplo)."""
        jd, fr = jday(
            instante.year,
            instante.month,
            instante.day,
            instante.hour,
            instante.minute,
            instante.second + instante.microsecond / 1e6,
        )
        erro, r, v = sat.satrec.sgp4(jd, fr)
        if erro:
            return None
        theta = gstime(jd + fr)
        c, s = math.cos(theta), math.sin(theta)
        # TEME -> terrestre (rotação de -theta em torno de z), com a velocidade
        # relativa à Terra que gira (para o Doppler).
        x, y, z = c * r[0] + s * r[1], -s * r[0] + c * r[1], r[2]
        omega = 7.292115e-5
        vx = c * v[0] + s * v[1] + omega * y
        vy = -s * v[0] + c * v[1] - omega * x
        vz = v[2]
        ox, oy, oz = self.posicao
        dx, dy, dz = x - ox, y - oy, z - oz
        distancia = math.sqrt(dx * dx + dy * dy + dz * dz)
        # Leste, norte e para cima no local da estação.
        leste = -self._sen_la * dx + self._cos_la * dy
        norte = (
            -self._sen_fi * self._cos_la * dx - self._sen_fi * self._sen_la * dy + self._cos_fi * dz
        )
        cima = (
            self._cos_fi * self._cos_la * dx + self._cos_fi * self._sen_la * dy + self._sen_fi * dz
        )
        azimute = math.degrees(math.atan2(leste, norte)) % 360
        elevacao = math.degrees(math.asin(max(-1.0, min(1.0, cima / distancia))))
        radial = (dx * vx + dy * vy + dz * vz) / distancia
        lat, lon, alt = _geodetica(x, y, z)
        return Visada(azimute, elevacao, distancia, radial, lat, lon, alt)


def instantes(inicio: datetime, fim: datetime, passo: timedelta) -> list[datetime]:
    saida = []
    t = inicio
    while t <= fim:
        saida.append(t)
        t += passo
    return saida


def doppler_hz(frequencia_hz: float, velocidade_radial_km_s: float) -> float:
    """Desvio Doppler visto na estação (negativo quando o satélite se afasta)."""
    return -frequencia_hz * velocidade_radial_km_s / 299_792.458
