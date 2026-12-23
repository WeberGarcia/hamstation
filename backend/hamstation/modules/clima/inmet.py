# SPDX-License-Identifier: GPL-3.0-or-later
"""Avisos meteorológicos oficiais do INMET (Fase 5, entrega 5b).

O INMET publica os avisos em vigor e os previstos em
``https://apiprevmet3.inmet.gov.br/avisos/ativos`` (JSON com as listas
``hoje`` e ``futuro``). Cada aviso traz o evento ("Tempestade", "Acumulado
de chuva", "Ventos costeiros"...), a severidade (Perigo Potencial, Perigo,
Grande Perigo), o período em horário de Brasília e o polígono da área em
GeoJSON (dentro de uma string). A estação mostra só os avisos cujo polígono
contém o ponto da estação (centro do grid locator).

Licença: o INMET permite reproduzir o conteúdo citando a fonte; os avisos
são dados "core" da OMM (livres e sem restrição).

O arquivo tem cerca de 500 kB; por isso a estação consulta a cada 30
minutos e não guarda a resposta inteira em disco (poupa o microSD).
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from hamstation.core.http import ErroFonte

FONTE = "INMET"
CAMINHO = "/avisos/ativos"
#: Os avisos usam o horário de Brasília, sem horário de verão desde 2019.
BRASILIA = timezone(timedelta(hours=-3))
#: Severidade do INMET -> ordem (1 a 3) e cor oficial.
SEVERIDADES = {
    "perigo potencial": (1, "#FFFE00"),
    "perigo": (2, "#F96602"),
    "grande perigo": (3, "#E00000"),
}

Ponto = tuple[float, float]


def _anel_contem(anel: list[Any], lon: float, lat: float) -> bool:
    """Ponto dentro do anel (lista de [lon, lat]), pelo método do raio."""
    dentro = False
    n = len(anel)
    for i in range(n):
        x1, y1 = anel[i][0], anel[i][1]
        x2, y2 = anel[i - 1][0], anel[i - 1][1]
        if (y1 > lat) != (y2 > lat):
            x = x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
            if lon < x:
                dentro = not dentro
    return dentro


def _poligono_contem(aneis: list[Any], lon: float, lat: float) -> bool:
    if not aneis or not _anel_contem(aneis[0], lon, lat):
        return False
    return not any(_anel_contem(buraco, lon, lat) for buraco in aneis[1:])


def area_contem(geometria: Any, lat: float, lon: float) -> bool:
    """O ponto está na área do aviso? Aceita Polygon e MultiPolygon do GeoJSON."""
    if not isinstance(geometria, dict):
        return False
    tipo, coordenadas = geometria.get("type"), geometria.get("coordinates")
    try:
        if tipo == "Polygon":
            return _poligono_contem(coordenadas, lon, lat)
        if tipo == "MultiPolygon":
            return any(_poligono_contem(p, lon, lat) for p in coordenadas)
        if tipo == "GeometryCollection":
            return any(area_contem(g, lat, lon) for g in geometria.get("geometries") or [])
    except (TypeError, IndexError, ZeroDivisionError):
        return False
    return False


def _data(texto: Any) -> datetime | None:
    """'2026-12-18 12:00' (horário de Brasília) -> datetime com fuso."""
    if not isinstance(texto, str):
        return None
    try:
        return datetime.strptime(texto.strip()[:16], "%Y-%m-%d %H:%M").replace(tzinfo=BRASILIA)
    except ValueError:
        return None


def _lista(valor: Any) -> list[str]:
    if isinstance(valor, list):
        return [str(v).strip() for v in valor if str(v).strip()]
    if isinstance(valor, str) and valor.strip():
        return [valor.strip()]
    return []


def ler_avisos(dados: Any, lat: float, lon: float, agora: datetime) -> list[dict[str, Any]]:
    """Avisos que cobrem o ponto e ainda não terminaram, do mais severo ao mais leve."""
    if not isinstance(dados, dict) or not any(
        isinstance(dados.get(k), list) for k in ("hoje", "futuro")
    ):
        raise ErroFonte("resposta do INMET sem as listas de avisos")
    vistos: set[Any] = set()
    avisos: list[dict[str, Any]] = []
    for lista in ("hoje", "futuro"):
        for item in dados.get(lista) or []:
            if not isinstance(item, dict) or item.get("encerrado"):
                continue
            ident = item.get("id")
            if ident in vistos:
                continue
            inicio, fim = _data(item.get("inicio")), _data(item.get("fim"))
            if fim is None or fim <= agora:
                continue
            try:
                geometria = json.loads(item.get("poligono") or "null")
            except (TypeError, ValueError):
                continue
            if not area_contem(geometria, lat, lon):
                continue
            vistos.add(ident)
            severidade = str(item.get("severidade") or "").strip()
            ordem, cor = SEVERIDADES.get(severidade.casefold(), (1, "#FFFE00"))
            avisos.append(
                {
                    "id": ident,
                    "codigo": item.get("codigo"),
                    "evento": str(item.get("descricao") or "Aviso").strip(),
                    "severidade": severidade or "Aviso",
                    "grau": ordem,
                    "cor": item.get("aviso_cor") or cor,
                    "inicio": inicio.isoformat() if inicio else None,
                    "fim": fim.isoformat(),
                    "em_vigor": inicio is None or inicio <= agora,
                    "riscos": _lista(item.get("riscos")),
                    "instrucoes": _lista(item.get("instrucoes")),
                    "link": f"https://avisos.inmet.gov.br/{ident}" if ident is not None else None,
                }
            )
    avisos.sort(key=lambda a: (-a["grau"], not a["em_vigor"], a["inicio"] or ""))
    return avisos
