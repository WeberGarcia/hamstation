# SPDX-License-Identifier: GPL-3.0-or-later
"""Últimos ouvidos da rede BrandMeister (Fase 5, entrega 5e).

A BrandMeister publica todas as chamadas da rede, ao vivo, num servidor
Socket.IO público (``wss://api.brandmeister.network/lh/socket.io``). O
protocolo é o Engine.IO 4 sobre WebSocket, simples o bastante para não
precisar de outra biblioteca:

* o servidor abre com ``0{...}`` (sessão e intervalo de ping);
* o cliente entra no espaço padrão com ``40`` e pede a sala "everything"
  com ``42["join","everything"]``;
* cada chamada chega como ``42["mqtt",{"topic":"LH","payload":"{...}"}]``;
* o servidor manda ``2`` (ping) e o cliente responde ``3`` (pong).

A rede inteira passa de 10 mensagens por segundo; a estação guarda só o que
interessa ao operador: DMR IDs do país escolhido (prefixo, 724 = Brasil),
os talkgroups favoritos e os indicativos monitorados.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

URL_PADRAO = "wss://api.brandmeister.network/lh/socket.io/?EIO=4&transport=websocket"
FONTE = "BrandMeister"
CREDITO = "Últimos ouvidos: rede BrandMeister (brandmeister.network)"


@dataclass(frozen=True)
class Chamada:
    sessao: str
    evento: str  # Session-Start, Session-Update ou Session-Stop
    indicativo: str
    nome: str
    dmr_id: int
    talkgroup: int
    nome_talkgroup: str
    grupo: bool
    inicio: datetime
    fim: datetime | None
    master: str
    via: str
    perda_pct: float | None

    @property
    def duracao_s(self) -> float | None:
        return None if self.fim is None else max(0.0, (self.fim - self.inicio).total_seconds())

    def como_dict(self) -> dict[str, Any]:
        return {
            "sessao": self.sessao,
            "indicativo": self.indicativo,
            "nome": self.nome,
            "dmr_id": self.dmr_id,
            "talkgroup": self.talkgroup,
            "nome_talkgroup": self.nome_talkgroup,
            "grupo": self.grupo,
            "inicio": self.inicio.isoformat(),
            "fim": self.fim.isoformat() if self.fim else None,
            "duracao_s": None if self.duracao_s is None else round(self.duracao_s),
            "master": self.master,
            "via": self.via,
            "perda_pct": self.perda_pct,
        }


def _inteiro(valor: Any) -> int:
    try:
        return int(valor)
    except (TypeError, ValueError):
        return 0


def _hora(valor: Any) -> datetime | None:
    n = _inteiro(valor)
    return datetime.fromtimestamp(n, UTC) if n > 0 else None


def ler_pacote(texto: str) -> dict[str, Any] | None:
    """Uma chamada a partir de um pacote ``42["mqtt",{...}]``; None para o resto."""
    if not texto.startswith("42"):
        return None
    try:
        evento = json.loads(texto[2:])
    except ValueError:
        return None
    if not (isinstance(evento, list) and len(evento) == 2 and evento[0] == "mqtt"):
        return None
    corpo = evento[1]
    if not isinstance(corpo, dict) or corpo.get("topic") != "LH":
        return None
    try:
        dados = json.loads(corpo.get("payload") or "")
    except ValueError:
        return None
    return dados if isinstance(dados, dict) else None


def ler_chamada(dados: dict[str, Any], nomes_tg: dict[int, str] | None = None) -> Chamada | None:
    """Chamada de voz a partir do JSON da BrandMeister (as de dados ficam de fora)."""
    tipos = dados.get("CallTypes") or []
    if "Voice" not in tipos:
        return None
    inicio = _hora(dados.get("Start"))
    if inicio is None:
        return None
    tg = _inteiro(dados.get("DestinationID"))
    grupo = "Group" in tipos
    alias = str(dados.get("TalkerAlias") or "").strip()
    indicativo = str(dados.get("SourceCall") or "").strip().upper()
    nome = str(dados.get("SourceName") or "").strip()
    if not nome and alias.upper().startswith(indicativo) and indicativo:
        nome = alias[len(indicativo) :].strip(" -")
    total = _inteiro(dados.get("TotalCount"))
    perdas = _inteiro(dados.get("LossCount"))
    nome_tg = str(dados.get("DestinationName") or "").strip() or (nomes_tg or {}).get(tg, "")
    return Chamada(
        sessao=str(dados.get("SessionID") or ""),
        evento=str(dados.get("Event") or ""),
        indicativo=indicativo,
        nome=nome[:40],
        dmr_id=_inteiro(dados.get("SourceID")),
        talkgroup=tg,
        nome_talkgroup=nome_tg[:40],
        grupo=grupo,
        inicio=inicio,
        fim=_hora(dados.get("Stop")),
        master=str(dados.get("Master") or ""),
        via=str(dados.get("LinkName") or "").strip()[:40],
        perda_pct=round(100 * perdas / total, 1) if total > 0 else None,
    )


def ler_talkgroups(dados: Any) -> dict[int, str]:
    """Nomes dos talkgroups (``/v2/talkgroup`` devolve ``{"724": "Brazil Nacional", ...}``)."""
    if not isinstance(dados, dict):
        return {}
    saida: dict[int, str] = {}
    for chave, nome in dados.items():
        n = _inteiro(chave)
        if n > 0 and isinstance(nome, str):
            saida[n] = nome.strip()[:40]
    return saida
