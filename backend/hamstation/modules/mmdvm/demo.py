# SPDX-License-Identifier: GPL-3.0-or-later
"""Hotspot simulado para o modo DEMONSTRAÇÃO (sem placa MMDVM).

Gera linhas no mesmo formato do log do MMDVMHost, para que a demonstração
passe pelo mesmo caminho da leitura real. Os indicativos usam o prefixo Q,
que não é atribuído a radioamadores, para nunca parecer uma estação real.
Nada disso é apresentado como dado real: o barramento marca as mensagens
como demonstração e a página mostra a faixa DEMONSTRAÇÃO.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

INDICATIVOS = ["Q1ABC", "Q2DEF", "Q3GHI", "Q5JKL", "Q7MNO", "Q8PQR", "Q4STU", "Q9VWX"]
#: Slot 1: talkgroups mundiais; slot 2: Brasil e regionais.
TALKGROUPS = {1: ["91", "214", "3100"], 2: ["724", "7242", "72421"]}

CONFIGURACAO_DEMO: dict[str, Any] = {
    "arquivo": "(demonstração)",
    "indicativo": None,
    "dmr_id": None,
    "duplex": True,
    "rx_hz": 434_200_000,
    "tx_hz": 439_200_000,
    "potencia": None,
    "cor_dmr": 1,
    "porta_modem": "/dev/ttyAMA0",
    "display": "OLED",
    "modos": ["DMR", "YSF", "P25", "NXDN"],
    "redes": ["DMR", "YSF", "P25", "NXDN"],
    "log": {"pasta": None, "prefixo": None, "rotacao": True},
}


def _carimbo(hora: datetime) -> str:
    return f"M: {hora:%Y-%m-%d %H:%M:%S}.{hora.microsecond // 1000:03d} "


@dataclass
class _Canal:
    proximo: datetime
    fim: datetime | None = None
    linha_fim: str = ""


class Simulador:
    """Devolve, a cada chamada, as linhas que o "hotspot" teria escrito até agora."""

    def __init__(self, indicativo: str, rng: random.Random | None = None) -> None:
        self.indicativo = indicativo
        self.rng = rng or random.Random()  # noqa: S311 (só demonstração, sem uso criptográfico)
        self._canais: dict[int, _Canal] = {}
        self._iniciado = False

    def partida(self, agora: datetime) -> list[str]:
        h = agora.astimezone(UTC)
        return [
            "I: " + f"{h:%Y-%m-%d %H:%M:%S}.000 MMDVM-Host-20261219 is starting",
            "I: " + f"{h:%Y-%m-%d %H:%M:%S}.400 MMDVM protocol version: 1, description: "
            "MMDVM_HS_Dual_Hat (simulado, modo demonstração)",
        ]

    def _chamada(self, slot: int, inicio: datetime) -> tuple[str, str, datetime]:
        rng = self.rng
        rf = rng.random() < 0.2
        de = self.indicativo if rf else rng.choice(INDICATIVOS)
        tg = rng.choice(TALKGROUPS[slot])
        duracao = round(rng.uniform(2.5, 28.0), 1)
        fim = inicio + timedelta(seconds=duracao)
        origem = "RF" if rf else "network"
        abre = f"DMR Slot {slot}, received {origem} voice header from {de} to TG {tg}"
        if rf:
            ber = round(rng.choice([0.0, 0.0, 0.2, 0.5, 1.4, 3.8]), 1)
            rssi = rng.randint(-95, -55)
            fecha = (
                f"DMR Slot {slot}, received RF end of voice transmission from {de} to TG {tg}, "
                f"{duracao:.1f} seconds, BER: {ber:.1f}%, RSSI: {rssi - 3}/{rssi + 3}/{rssi} dBm"
            )
        else:
            perda = rng.choice([0, 0, 0, 0, 1, 2, 6])
            fecha = (
                f"DMR Slot {slot}, received network end of voice transmission from {de} to TG "
                f"{tg}, {duracao:.1f} seconds, {perda}% packet loss, BER: 0.0%"
            )
        return _carimbo(inicio) + abre, _carimbo(fim) + fecha, fim

    def linhas(self, agora: datetime) -> list[str]:
        saida: list[str] = []
        if not self._iniciado:
            self._iniciado = True
            saida += self.partida(agora)
            for slot in (1, 2):
                atraso = self.rng.uniform(1, 6) if slot == 2 else self.rng.uniform(8, 25)
                self._canais[slot] = _Canal(proximo=agora + timedelta(seconds=atraso))
        for slot, canal in self._canais.items():
            if canal.fim is not None and agora >= canal.fim:
                saida.append(canal.linha_fim)
                canal.fim = None
                pausa = self.rng.uniform(3, 20) if slot == 2 else self.rng.uniform(20, 90)
                canal.proximo = agora + timedelta(seconds=pausa)
            elif canal.fim is None and agora >= canal.proximo:
                abre, fecha, fim = self._chamada(slot, agora)
                saida.append(abre)
                canal.fim, canal.linha_fim = fim, fecha
        return saida
