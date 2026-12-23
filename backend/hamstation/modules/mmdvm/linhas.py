# SPDX-License-Identifier: GPL-3.0-or-later
"""Leitura das linhas de log do MMDVMHost (Fase 6, entrega 6a).

O MMDVMHost escreve uma linha por acontecimento, sempre no mesmo formato::

    M: 2026-12-21 15:00:01.234 DMR Slot 2, received network voice header from Q1ABC to TG 724

A letra é o nível (D, M, I, W, E, F) e a hora é UTC. O mesmo texto aparece no
arquivo de log (Pi-Star, WPSD e versões do MMDVMHost até 2025), na saída
padrão e no tópico MQTT ``log`` das versões novas, por isso a leitura não
depende de onde a linha veio.

Os formatos foram conferidos no código do MMDVMHost (g4klx/MMDVMHost, GPL-2.0):
DMRSlot.cpp, YSFControl.cpp, P25Control.cpp, NXDNControl.cpp, DStarControl.cpp,
Modem.cpp e MMDVM-Host.cpp. Linhas desconhecidas são ignoradas.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime

RE_LINHA = re.compile(r"^([DMIWEF]): (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)(?:\.(\d{1,3}))? (.*)$")

_MODO = r"(?P<modo>DMR Slot (?P<slot>[12])|YSF|P25|NXDN|D-Star)"

RE_TRANSMISSAO = re.compile(
    _MODO + r", (?:received (?P<origem>RF|network) (?P<evento>voice header|late entry|header"
    r"|voice transmission|transmission|data|end of voice transmission|end of transmission)"
    r"|(?P<fim_rede>network end of transmission)"
    r"|(?P<perdida>(?:RF )?(?:voice )?transmission lost))"
    r" from (?P<de>.+?) to (?P<para>.+?)(?P<resto>, .*)?$"
)
RE_WATCHDOG = re.compile(_MODO + r", network watchdog has expired(?P<resto>.*)$")
RE_ESGOTADO = re.compile(_MODO + r", (?P<origem>RF|network) user has timed out$")
RE_REJEITADO_DMR = re.compile(
    r"DMR Slot (?P<slot>[12]), RF user (?P<de>\d+) rejected(?: for using TG (?P<para>\d+))?$"
)
RE_REJEITADO = re.compile(
    r"(?P<modo>YSF|D-Star), invalid access attempt from (?P<de>.+?)(?: to (?P<para>.+))?$"
)
RE_MODEM = re.compile(r"MMDVM protocol version: (\d+), description: (.*)$")
RE_PARTIDA = re.compile(r"MMDVM-?Host-(\S+) is starting$")
RE_PARADA = re.compile(r"MMDVM-?Host(?:-\S+)? (?:has stopped|is stopping|exited on receipt of .*)$")
RE_MODO = re.compile(r"Mode set to (\S+)$")

RE_SEGUNDOS = re.compile(r"([\d.]+) seconds")
RE_PERDA = re.compile(r"(\d+)% packet loss")
RE_BER = re.compile(r"BER: ([\d.]+)%")
RE_RSSI = re.compile(r"RSSI: (-?\d+)/(-?\d+)/(-?\d+) ?dBm")
#: "DG-ID 0 at YSF724" (YSF) e "CQCQCQ via REF001 C" (D-Star) dizem por onde veio.
RE_VIA = re.compile(r"^(?P<para>.*?)\s+(?:at|via)\s+(?P<via>.+)$")

MODOS = ("DMR", "YSF", "P25", "NXDN", "D-Star")


@dataclass(frozen=True)
class Evento:
    """Um acontecimento lido do log, já sem o texto em inglês."""

    hora: datetime
    #: inicio, fim, perdida, esgotado, rejeitado, modem, partida, parada, modo
    tipo: str
    modo: str | None = None
    slot: int | None = None
    #: "rf" (alguém transmitiu para o hotspot) ou "rede" (veio da internet).
    origem: str | None = None
    de: str | None = None
    para: str | None = None
    grupo: bool = False
    via: str | None = None
    duracao_s: float | None = None
    ber_pct: float | None = None
    perda_pct: float | None = None
    rssi_dbm: int | None = None
    texto: str | None = None

    @property
    def canal(self) -> str | None:
        """DMR tem dois canais (os slots); os outros modos, um só."""
        if self.modo is None:
            return None
        return f"DMR{self.slot}" if self.modo == "DMR" else self.modo


def _limpar(texto: str | None) -> str | None:
    if texto is None:
        return None
    texto = " ".join(texto.split())
    return texto or None


def _modo(grupos: dict[str, str | None]) -> tuple[str, int | None]:
    if grupos.get("slot"):
        return "DMR", int(grupos["slot"])
    return str(grupos["modo"]), None


def _medidas(resto: str | None) -> dict[str, float | int | None]:
    resto = resto or ""
    seg = RE_SEGUNDOS.search(resto)
    perda = RE_PERDA.search(resto)
    ber = RE_BER.search(resto)
    rssi = RE_RSSI.search(resto)
    return {
        "duracao_s": float(seg.group(1)) if seg else None,
        "perda_pct": float(perda.group(1)) if perda else None,
        "ber_pct": float(ber.group(1)) if ber else None,
        # Mínimo/máximo/média: guarda a média.
        "rssi_dbm": int(rssi.group(3)) if rssi else None,
    }


def _destino(para: str) -> tuple[str | None, bool, str | None]:
    """Separa o destino, se é grupo (talkgroup) e por onde veio."""
    via = None
    m = RE_VIA.match(para.strip())
    if m:
        para, via = m.group("para"), _limpar(m.group("via"))
    para = para.strip()
    grupo = False
    if para.startswith("TG "):
        para, grupo = para[3:].strip(), True
    elif para.startswith("DG-ID "):
        grupo = True
    return _limpar(para), grupo, via


def ler(linha: str) -> Evento | None:
    """Converte uma linha do log num :class:`Evento` (ou ``None`` se não interessa)."""
    m = RE_LINHA.match(linha.rstrip("\r\n"))
    if not m:
        return None
    try:
        hora = datetime.strptime(m.group(2), "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
    except ValueError:
        return None
    if m.group(3):
        hora = hora.replace(microsecond=int(m.group(3).ljust(3, "0")) * 1000)
    texto = m.group(4).strip()

    if t := RE_TRANSMISSAO.match(texto):
        g = t.groupdict()
        modo, slot = _modo(g)
        para, grupo, via = _destino(g["para"])
        if g["perdida"]:
            tipo, origem = "perdida", "rf"
        elif g["fim_rede"]:
            tipo, origem = "fim", "rede"
        else:
            tipo = "fim" if g["evento"].startswith("end of") else "inicio"
            origem = "rf" if g["origem"] == "RF" else "rede"
        return Evento(
            hora=hora,
            tipo=tipo,
            modo=modo,
            slot=slot,
            origem=origem,
            de=_limpar(g["de"]),
            para=para,
            grupo=grupo,
            via=via,
            **_medidas(g["resto"]),
        )
    if t := RE_WATCHDOG.match(texto):
        modo, slot = _modo(t.groupdict())
        return Evento(
            hora=hora,
            tipo="perdida",
            modo=modo,
            slot=slot,
            origem="rede",
            **_medidas(t.group("resto")),
        )
    if t := RE_ESGOTADO.match(texto):
        modo, slot = _modo(t.groupdict())
        origem = "rf" if t.group("origem") == "RF" else "rede"
        return Evento(hora=hora, tipo="esgotado", modo=modo, slot=slot, origem=origem)
    if t := RE_REJEITADO_DMR.match(texto):
        return Evento(
            hora=hora,
            tipo="rejeitado",
            modo="DMR",
            slot=int(t.group("slot")),
            origem="rf",
            de=t.group("de"),
            para=t.group("para"),
            grupo=t.group("para") is not None,
        )
    if t := RE_REJEITADO.match(texto):
        para, grupo, _via = _destino(t.group("para") or "")
        return Evento(
            hora=hora,
            tipo="rejeitado",
            modo=t.group("modo"),
            origem="rf",
            de=_limpar(t.group("de")),
            para=para,
            grupo=grupo,
        )
    if t := RE_MODEM.match(texto):
        return Evento(hora=hora, tipo="modem", texto=_limpar(t.group(2)))
    if t := RE_PARTIDA.match(texto):
        return Evento(hora=hora, tipo="partida", texto=t.group(1))
    if RE_PARADA.match(texto):
        return Evento(hora=hora, tipo="parada")
    if t := RE_MODO.match(texto):
        return Evento(hora=hora, tipo="modo", texto=t.group(1))
    return None
