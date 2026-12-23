# SPDX-License-Identifier: GPL-3.0-or-later
"""Proteção da estação: risco de raios e de vento forte (Fase 5, entrega 5b).

A avaliação usa a previsão do Open-Meteo para o ponto da estação:

* **Perigo:** trovoada agora (códigos 95, 96 e 99 da OMM nas condições atuais).
* **Atenção:** trovoada prevista nas próximas 3 horas; ou instabilidade forte
  (CAPE de 1500 J/kg ou mais) com chance de chuva de 50 % ou mais na mesma
  hora; ou rajadas de 60 km/h ou mais, agora ou nas próximas 3 horas.

É uma estimativa de modelo, não detecção de raios: a página e os alertas
dizem isso. A recomendação é a de sempre: com trovoada por perto,
desconectar as antenas e aterrar, e não transmitir.

Os alertas vão para a categoria "Proteção da estação" (segurança: não pode
ser desativada nem silenciada) e avisam uma vez quando o risco começa e uma
vez quando termina.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from hamstation.core.alertas import Nivel
from hamstation.modules.base import Contexto
from hamstation.modules.clima.openmeteo import TROVOADA

JANELA = timedelta(hours=3)
CAPE_FORTE = 1500.0
CHUVA_PROVAVEL = 50
RAJADA_FORTE = 60.0
#: Previsão mais velha que isto não gera alerta (por exemplo, a cópia guardada
#: depois de horas desligado).
IDADE_MAXIMA = timedelta(hours=2)

RECOMENDACAO = "Desconecte e aterre as antenas e não transmita até a tempestade passar."


def _hora(iso: str | None) -> datetime | None:
    return datetime.fromisoformat(iso) if iso else None


def avaliar(previsao: dict[str, Any], agora: datetime, fuso: str) -> dict[str, Any]:
    """Nível de risco ("normal", "atencao" ou "perigo") e os motivos, em português."""
    atual = previsao.get("atual") or {}
    motivos: list[str] = []
    nivel = "normal"
    raios = False

    if atual.get("codigo") in TROVOADA:
        nivel, raios = "perigo", True
        motivos.append(f"{atual.get('descricao') or 'Trovoada'} agora no local da estação")

    limite = agora + JANELA
    proximas = [
        h
        for h in previsao.get("horas") or []
        if (inicio := _hora(h.get("hora"))) is not None
        and agora - timedelta(hours=1) < inicio <= limite
    ]
    trovoada = [h for h in proximas if h.get("codigo") in TROVOADA]
    instavel = [
        h
        for h in proximas
        if (h.get("cape") or 0) >= CAPE_FORTE and (h.get("prob_chuva") or 0) >= CHUVA_PROVAVEL
    ]
    if trovoada and not raios:
        raios = True
        nivel = "atencao"
        inicio = _hora(trovoada[0]["hora"]) or agora
        hora = max(inicio, agora).astimezone(ZoneInfo(fuso)).strftime("%Hh")
        motivos.append(f"Trovoada prevista a partir das {hora}")
    elif instavel and not raios:
        raios = True
        nivel = "atencao"
        cape = max(h["cape"] for h in instavel)
        motivos.append(f"Atmosfera muito instável (CAPE {cape:.0f} J/kg) com chuva provável")

    rajadas = [v for v in [atual.get("rajada_kmh"), *(h.get("rajada_kmh") for h in proximas)] if v]
    vento = max(rajadas, default=0.0)
    if vento >= RAJADA_FORTE:
        if nivel == "normal":
            nivel = "atencao"
        motivos.append(f"Rajadas de até {vento:.0f} km/h")

    return {
        "nivel": nivel,
        "raios": raios,
        "vento_forte": vento >= RAJADA_FORTE,
        "motivos": motivos,
    }


class AlertasProtecao:
    """Transforma a avaliação em alertas de segurança, uma vez por evento."""

    def avaliar(self, contexto: Contexto, previsao: dict[str, Any], agora: datetime) -> None:
        """Usa ``previsao["protecao"]``, calculado pelo módulo na mesma atualização."""
        obtido = _hora(previsao.get("obtido_em"))
        if obtido is None or agora - obtido > IDADE_MAXIMA:
            return
        risco = previsao.get("protecao")
        if not risco:
            return
        perigo = risco["nivel"] == "perigo"
        motivos = "; ".join(m for m in risco["motivos"] if "Rajadas" not in m)
        contexto.alertas.condicao(
            "protecao.raios",
            risco["raios"],
            categoria="protecao",
            nivel=Nivel.PERIGO if perigo else Nivel.ATENCAO,
            titulo="Trovoada no local da estação" if perigo else "Risco de raios",
            mensagem=f"{motivos}. {RECOMENDACAO} (estimativa do Open-Meteo)",
            titulo_normal="Risco de raios encerrado",
            mensagem_normal="A previsão não indica mais trovoada nas próximas 3 horas.",
        )
        rajada = next((m for m in risco["motivos"] if m.startswith("Rajadas")), "")
        contexto.alertas.condicao(
            "protecao.vento",
            risco["vento_forte"],
            categoria="protecao",
            nivel=Nivel.ATENCAO,
            titulo="Vento forte",
            mensagem=f"{rajada} agora ou nas próximas 3 horas. Confira antenas e mastros."
            " (estimativa do Open-Meteo)",
            titulo_normal="Vento forte encerrado",
            mensagem_normal="A previsão não indica mais rajadas fortes nas próximas 3 horas.",
        )
