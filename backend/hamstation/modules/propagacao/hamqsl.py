# SPDX-License-Identifier: GPL-3.0-or-later
"""Condição das bandas calculada por Paul Herrman, N0NBH (hamqsl.com).

O arquivo XML é atualizado a cada 3 horas e pode ser usado livremente desde
que o crédito ao N0NBH seja mantido. Traz a condição de HF em quatro grupos
de bandas (dia e noite) e os fenômenos de VHF (aurora e E esporádica).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from xml.etree import ElementTree

from hamstation.core.http import ErroFonte

FONTE = "N0NBH (hamqsl.com)"

CONDICOES = {"good": "boa", "fair": "regular", "poor": "ruim"}


def _texto(no: ElementTree.Element | None) -> str | None:
    if no is None or no.text is None:
        return None
    valor = no.text.strip()
    return valor or None


def _data(texto: str | None) -> str | None:
    if not texto:
        return None
    try:
        return datetime.strptime(texto.strip(), "%d %b %Y %H%M GMT").replace(tzinfo=UTC).isoformat()
    except ValueError:
        return None


def ler_bandas(texto: Any) -> dict[str, Any]:
    if not isinstance(texto, str) or "<solar" not in texto:
        raise ErroFonte("formato inesperado: hamqsl sem <solar>")
    # Proteção contra entidades XML maliciosas: o arquivo legítimo não tem DOCTYPE.
    if "<!DOCTYPE" in texto.upper() or "<!ENTITY" in texto.upper():
        raise ErroFonte("formato inesperado: hamqsl com DOCTYPE")
    try:
        # Sem DOCTYPE (recusado acima) não há entidades a expandir.
        raiz = ElementTree.fromstring(texto.strip())  # noqa: S314
    except ElementTree.ParseError as erro:
        raise ErroFonte("formato inesperado: XML inválido do hamqsl") from erro
    dados = raiz.find("solardata")
    if dados is None:
        raise ErroFonte("formato inesperado: hamqsl sem solardata")

    grupos: dict[str, dict[str, str | None]] = {}
    for banda in dados.iterfind("calculatedconditions/band"):
        nome, periodo = banda.get("name"), banda.get("time")
        if not nome or periodo not in ("day", "night"):
            continue
        valor = (_texto(banda) or "").lower()
        chave = "dia" if periodo == "day" else "noite"
        grupos.setdefault(nome, {"dia": None, "noite": None})[chave] = CONDICOES.get(valor)
    if not grupos:
        raise ErroFonte("formato inesperado: hamqsl sem condições de banda")

    vhf = []
    for fen in dados.iterfind("calculatedvhfconditions/phenomenon"):
        estado = _texto(fen) or ""
        vhf.append(
            {
                "fenomeno": fen.get("name"),
                "local": fen.get("location"),
                "estado": estado,
                "aberta": bool(estado) and estado.lower() != "band closed",
            }
        )

    return {
        "bandas": [{"faixa": nome, **valores} for nome, valores in grupos.items()],
        "vhf": vhf,
        "ruido": _texto(dados.find("signalnoise")),
        "campo_geomagnetico": _texto(dados.find("geomagfield")),
        "medido_em": _data(_texto(dados.find("updated"))),
    }
