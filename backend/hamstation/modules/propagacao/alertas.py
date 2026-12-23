# SPDX-License-Identifier: GPL-3.0-or-later
"""Alertas de atividade solar (entrega 3c).

* Tempestade geomagnética: Kp 5 ou mais (G1). Termina quando o Kp volta
  abaixo de 4, para não avisar de novo a cada oscilação entre 4 e 5.
* Erupção solar: raios X na classe M ou X (apagão de rádio R1 ou maior no
  lado iluminado da Terra). Termina quando o fluxo volta à classe C ou menor.
* Evento de prótons: escala S 1 ou mais (absorção nas regiões polares).

Cada evento avisa uma vez quando começa e uma vez quando termina. Medições
antigas (por exemplo, a última cópia guardada depois de dias desligado)
não disparam alertas.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from hamstation.core.alertas import Nivel
from hamstation.modules.base import Contexto
from hamstation.modules.propagacao import noaa

#: Idade máxima da medição para valer como alerta.
IDADE_MAXIMA = {
    "kp": timedelta(hours=6),
    "raiosx": timedelta(minutes=30),
    "escalas": timedelta(hours=3),
}

KP_TEMPESTADE = 5.0
KP_FIM = 4.0


def _num(valor: float) -> str:
    return f"{valor:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _hora(iso: str | None) -> str:
    data = noaa.data_utc(iso)
    return data.strftime("%H:%M UTC") if data else "horário desconhecido"


class AlertasSolares:
    def __init__(self, relogio=lambda: datetime.now(UTC)) -> None:
        self._relogio = relogio
        self._tempestade = False

    def _recente(self, coleta: str, valores: dict[str, Any]) -> bool:
        medido = noaa.data_utc(valores.get("medido_em"))
        if medido is None:
            return False
        return self._relogio() - medido <= IDADE_MAXIMA[coleta]

    def avaliar(self, contexto: Contexto, coleta: str, valores: dict[str, Any]) -> None:
        if coleta not in IDADE_MAXIMA or not self._recente(coleta, valores):
            return
        if coleta == "kp":
            self._kp(contexto, valores)
        elif coleta == "raiosx":
            self._raiosx(contexto, valores)
        elif coleta == "escalas":
            self._protons(contexto, valores)

    def _kp(self, contexto: Contexto, v: dict[str, Any]) -> None:
        kp = v.get("kp")
        if kp is None:
            return
        if kp >= KP_TEMPESTADE:
            self._tempestade = True
        elif kp < KP_FIM:
            self._tempestade = False
        g = min(5, int(kp) - 4) if kp >= KP_TEMPESTADE else 0
        contexto.alertas.condicao(
            "solar.tempestade",
            self._tempestade,
            categoria="solar",
            nivel=Nivel.PERIGO if kp >= 7 else Nivel.ATENCAO,
            titulo=f"Tempestade geomagnética (G{g})" if g else "Tempestade geomagnética",
            mensagem=(
                f"Kp {_num(kp)} às {_hora(v.get('medido_em'))}. Espere ruído alto e "
                "desvanecimento em HF, principalmente nas bandas altas e em rotas polares."
            ),
            titulo_normal="Tempestade geomagnética terminou",
            mensagem_normal=f"Kp {_num(kp)} às {_hora(v.get('medido_em'))}.",
            dados={"kp": kp, "medido_em": v.get("medido_em")},
        )

    def _raiosx(self, contexto: Contexto, v: dict[str, Any]) -> None:
        classe = (v.get("classe") or "").strip().upper()
        if not classe:
            return
        letra = classe[0]
        ativa = letra in ("M", "X")
        contexto.alertas.condicao(
            "solar.erupcao",
            ativa,
            categoria="solar",
            nivel=Nivel.PERIGO if letra == "X" else Nivel.ATENCAO,
            titulo=f"Erupção solar {classe}",
            mensagem=(
                f"Raios X na classe {classe} às {_hora(v.get('medido_em'))}. Possível apagão "
                "de HF no lado iluminado da Terra, pior nas bandas baixas."
            ),
            titulo_normal="Erupção solar terminou",
            mensagem_normal=f"Raios X de volta à classe {classe}.",
            dados={"classe": classe, "medido_em": v.get("medido_em")},
        )

    def _protons(self, contexto: Contexto, v: dict[str, Any]) -> None:
        s = (v.get("atual") or {}).get("S")
        if s is None:
            return
        contexto.alertas.condicao(
            "solar.protons",
            s >= 1,
            categoria="solar",
            nivel=Nivel.PERIGO if s >= 3 else Nivel.ATENCAO,
            titulo=f"Evento de prótons (S{s})",
            mensagem="Absorção de HF nas regiões polares (PCA). Rotas pelos polos prejudicadas.",
            titulo_normal="Evento de prótons terminou",
            dados={"s": s, "medido_em": v.get("medido_em")},
        )
