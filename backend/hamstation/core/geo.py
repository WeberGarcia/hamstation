# SPDX-License-Identifier: GPL-3.0-or-later
"""Geografia da estação: grid locator (Maidenhead) e coordenadas."""

from __future__ import annotations

import re

_LOCATOR = re.compile(r"^[A-R]{2}\d{2}([A-X]{2})?$")


def coordenadas_para_locator(lat: float, lon: float) -> str:
    """Grid locator de 6 caracteres (subquadrado) de uma latitude e longitude."""
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError(f"coordenadas fora do globo: {lat}, {lon}")
    x = min(lon + 180, 359.9999)
    y = min(lat + 90, 179.9999)
    return (
        chr(ord("A") + int(x // 20))
        + chr(ord("A") + int(y // 10))
        + str(int(x % 20 // 2))
        + str(int(y % 10))
        + chr(ord("a") + int(x % 2 * 12))
        + chr(ord("a") + int(y % 1 * 24))
    )


def locator_para_coordenadas(locator: str) -> tuple[float, float]:
    """Centro do quadrado do grid locator, como (latitude, longitude) em graus.

    Aceita 4 caracteres (quadrado de 1° por 2°) ou 6 (subquadrado de 2,5' por 5').
    """
    loc = locator.strip().upper()
    if not _LOCATOR.match(loc):
        raise ValueError(f"grid locator inválido: {locator!r}")
    lon = (ord(loc[0]) - ord("A")) * 20 - 180 + int(loc[2]) * 2
    lat = (ord(loc[1]) - ord("A")) * 10 - 90 + int(loc[3])
    if len(loc) == 6:
        lon += (ord(loc[4]) - ord("A")) * 5 / 60 + 2.5 / 60
        lat += (ord(loc[5]) - ord("A")) * 2.5 / 60 + 1.25 / 60
    else:
        lon += 1
        lat += 0.5
    return round(lat, 4), round(lon, 4)
