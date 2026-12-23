# SPDX-License-Identifier: GPL-3.0-or-later
"""Frequências dos satélites: transmissores do SatNOGS DB (entrega 5d).

O SatNOGS DB (Libre Space Foundation) é um banco aberto e colaborativo de
transmissores de satélites, sob a licença CC BY-SA 4.0. A estação baixa a
lista inteira uma vez por dia e guarda só os transmissores ativos
(a lista completa, com uns 5 mil itens, não fica na memória).

Tipos do SatNOGS: "Transmitter" (só desce: beacon, telemetria),
"Transceiver" (repetidora FM: sobe e desce num canal) e "Transponder"
(linear: uma faixa sobe e outra desce, às vezes invertida).
"""

from __future__ import annotations

from typing import Any

CAMINHO = "/api/transmitters/?format=json"
FONTE = "SatNOGS DB"
CREDITO = "Frequências: SatNOGS DB (db.satnogs.org), CC BY-SA 4.0"
TIPOS = {"Transponder": "transponder", "Transceiver": "repetidora", "Transmitter": "baliza"}
_ORDEM = {"transponder": 0, "repetidora": 1, "baliza": 2}


class ErroTransmissores(ValueError):
    """A resposta do SatNOGS não está no formato esperado."""


def _hz(valor: Any) -> int | None:
    if valor is None:
        return None
    try:
        hz = int(valor)
    except (TypeError, ValueError):
        return None
    return hz if hz > 0 else None


def ler_transmissores(
    dados: Any, norads: set[int] | None = None
) -> dict[int, list[dict[str, Any]]]:
    """Transmissores ativos por número NORAD (só dos satélites pedidos, se informados).

    Ficam de fora os inativos e os que não têm frequência de descida. Os que
    o SatNOGS marca com "violação de frequência" (sem coordenação da IARU,
    como o RS-44) continuam, com a marca ``sem_coordenacao``.
    """
    if not isinstance(dados, list):
        raise ErroTransmissores("o SatNOGS não devolveu uma lista de transmissores")
    saida: dict[int, list[dict[str, Any]]] = {}
    for t in dados:
        if not isinstance(t, dict):
            continue
        norad = t.get("norad_cat_id")
        if not isinstance(norad, int) or (norads is not None and norad not in norads):
            continue
        if t.get("status") != "active":
            continue
        descida = _hz(t.get("downlink_low"))
        if descida is None:
            continue
        tipo = TIPOS.get(str(t.get("type")), "baliza")
        saida.setdefault(norad, []).append(
            {
                "descricao": str(t.get("description") or "").strip()[:80],
                "tipo": tipo,
                "subida_min": _hz(t.get("uplink_low")),
                "subida_max": _hz(t.get("uplink_high")),
                "descida_min": descida,
                "descida_max": _hz(t.get("downlink_high")),
                "modo": t.get("mode") or None,
                "modo_subida": t.get("uplink_mode") or None,
                "invertido": bool(t.get("invert")),
                "nao_confirmado": bool(t.get("unconfirmed")),
                "sem_coordenacao": bool(t.get("frequency_violation")),
            }
        )
    for lista in saida.values():
        lista.sort(key=lambda x: (_ORDEM[x["tipo"]], x["descida_min"]))
    return saida


def modos(transmissores: list[dict[str, Any]]) -> list[str]:
    """Resumo curto para a lista: FM (repetidora de voz), APRS e SSB (transponder linear)."""
    saida: set[str] = set()
    for t in transmissores:
        if t["tipo"] == "transponder":
            saida.add("SSB")
        elif t["tipo"] == "repetidora":
            modo = (t["modo"] or "").upper()
            saida.add("APRS" if modo in {"AFSK", "APRS"} else "FM" if modo == "FM" else modo)
    return sorted(m for m in saida if m)
