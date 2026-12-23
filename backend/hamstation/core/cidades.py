# SPDX-License-Identifier: GPL-3.0-or-later
"""Busca de cidade para o assistente de primeira configuração (R13).

Usa a API de geocodificação do Open-Meteo, a mesma fonte do clima. Só o nome
digitado sai da estação, e só quando o operador pede a busca. A resposta vira
cidade, estado, país, fuso horário e grid locator; nada é gravado aqui.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx2

from hamstation.core.geo import coordenadas_para_locator
from hamstation.core.http import USER_AGENT

MAXIMO = 8


class ErroBusca(Exception):
    pass


@dataclass(frozen=True)
class Cidade:
    nome: str
    estado: str | None
    pais: str | None
    latitude: float
    longitude: float
    fuso_horario: str | None
    grid_locator: str

    def como_dict(self) -> dict[str, Any]:
        return asdict(self)


def _fuso(valor: object) -> str | None:
    if not isinstance(valor, str):
        return None
    try:
        ZoneInfo(valor)
    except (ZoneInfoNotFoundError, ValueError):
        return None
    return valor


def ler_resultados(dados: dict[str, Any]) -> list[Cidade]:
    cidades = []
    for r in dados.get("results") or []:
        try:
            lat, lon = float(r["latitude"]), float(r["longitude"])
            nome = str(r["name"])[:80]
        except (KeyError, TypeError, ValueError):
            continue
        cidades.append(
            Cidade(
                nome=nome,
                estado=str(r["admin1"])[:80] if r.get("admin1") else None,
                pais=str(r["country"])[:60] if r.get("country") else None,
                latitude=round(lat, 4),
                longitude=round(lon, 4),
                fuso_horario=_fuso(r.get("timezone")),
                grid_locator=coordenadas_para_locator(lat, lon),
            )
        )
    return cidades[:MAXIMO]


async def buscar(
    base_url: str, nome: str, transporte: httpx2.AsyncBaseTransport | None = None
) -> list[Cidade]:
    nome = nome.strip()
    if len(nome) < 2:
        return []
    try:
        async with httpx2.AsyncClient(
            headers={"User-Agent": USER_AGENT}, timeout=10.0, transport=transporte
        ) as cliente:
            resposta = await cliente.get(
                f"{base_url.rstrip('/')}/v1/search",
                params={"name": nome[:80], "count": MAXIMO, "language": "pt", "format": "json"},
            )
            resposta.raise_for_status()
            return ler_resultados(resposta.json())
    except (httpx2.HTTPError, ValueError) as erro:
        raise ErroBusca(
            "não foi possível buscar a cidade agora; digite o grid locator ou tente de novo"
        ) from erro
