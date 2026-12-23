# SPDX-License-Identifier: GPL-3.0-or-later
"""Previsão do tempo do Open-Meteo (open-meteo.com).

Dados sob a licença CC BY 4.0, gratuitos para uso não comercial, sem chave,
com limite de 10 mil consultas por dia por endereço IP. A estação consulta
a cada 15 minutos (96 consultas por dia), no ritmo em que o Open-Meteo
atualiza as condições atuais.

Os horários são pedidos em ``unixtime`` (segundos UTC), para não depender
do fuso de quem lê. Os dias da previsão diária começam à meia-noite do fuso
da estação.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from hamstation.core.http import ErroFonte

FONTE = "Open-Meteo"
CREDITO = "Dados do tempo: Open-Meteo.com (CC BY 4.0)"

ATUAL = (
    "temperature_2m",
    "relative_humidity_2m",
    "apparent_temperature",
    "is_day",
    "precipitation",
    "weather_code",
    "cloud_cover",
    "pressure_msl",
    "wind_speed_10m",
    "wind_direction_10m",
    "wind_gusts_10m",
)
HORARIO = (
    "temperature_2m",
    "precipitation_probability",
    "precipitation",
    "weather_code",
    "wind_speed_10m",
    "wind_gusts_10m",
    "cape",
)
DIARIO = (
    "weather_code",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "precipitation_probability_max",
    "wind_speed_10m_max",
    "wind_gusts_10m_max",
    "sunrise",
    "sunset",
)

#: Códigos de tempo da OMM (WMO 4677, versão resumida usada pelo Open-Meteo).
DESCRICOES: dict[int, str] = {
    0: "Céu limpo",
    1: "Predomínio de sol",
    2: "Parcialmente nublado",
    3: "Nublado",
    45: "Nevoeiro",
    48: "Nevoeiro com geada",
    51: "Garoa fraca",
    53: "Garoa",
    55: "Garoa forte",
    56: "Garoa congelante",
    57: "Garoa congelante forte",
    61: "Chuva fraca",
    63: "Chuva",
    65: "Chuva forte",
    66: "Chuva congelante",
    67: "Chuva congelante forte",
    71: "Neve fraca",
    73: "Neve",
    75: "Neve forte",
    77: "Grãos de neve",
    80: "Pancadas de chuva fracas",
    81: "Pancadas de chuva",
    82: "Pancadas de chuva fortes",
    85: "Pancadas de neve",
    86: "Pancadas de neve fortes",
    95: "Trovoada",
    96: "Trovoada com granizo",
    99: "Trovoada com granizo forte",
}
#: Códigos que indicam trovoada (risco de raios).
TROVOADA = frozenset({95, 96, 99})
HORAS_PREVISAO = 24


def caminho_previsao(lat: float, lon: float, fuso: str) -> str:
    """Caminho (com a consulta) da previsão para o ponto, a partir da base do servidor."""
    parametros = {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "current": ",".join(ATUAL),
        "hourly": ",".join(HORARIO),
        "daily": ",".join(DIARIO),
        "timezone": fuso,
        "timeformat": "unixtime",
        "wind_speed_unit": "kmh",
        "forecast_days": 7,
    }
    return "/v1/forecast?" + urlencode(parametros, safe=",/")


def descricao(codigo: int | None) -> str | None:
    if codigo is None:
        return None
    return DESCRICOES.get(codigo, f"Código {codigo}")


def _num(valor: Any) -> float | None:
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        return None
    return float(valor)


def _int(valor: Any) -> int | None:
    numero = _num(valor)
    return None if numero is None else round(numero)


def _iso(segundos: Any) -> str | None:
    numero = _num(segundos)
    if numero is None:
        return None
    return datetime.fromtimestamp(numero, UTC).isoformat()


def _coluna(bloco: dict[str, Any], nome: str, i: int) -> Any:
    lista = bloco.get(nome)
    if isinstance(lista, list) and i < len(lista):
        return lista[i]
    return None


def ler_previsao(dados: Any, agora: datetime, fuso: str) -> dict[str, Any]:
    """Converte a resposta do Open-Meteo no formato usado pela estação.

    Leitura tolerante: um campo que falta vira ``None``; só a falta do bloco
    ``current`` invalida a resposta.
    """
    if not isinstance(dados, dict) or not isinstance(dados.get("current"), dict):
        if isinstance(dados, dict) and dados.get("error"):
            raise ErroFonte(f"Open-Meteo recusou a consulta: {dados.get('reason', 'erro')}")
        raise ErroFonte("resposta do Open-Meteo sem as condições atuais")
    atual = dados["current"]
    codigo = _int(atual.get("weather_code"))
    resultado: dict[str, Any] = {
        "fonte": FONTE,
        "credito": CREDITO,
        "local": {
            "latitude": _num(dados.get("latitude")),
            "longitude": _num(dados.get("longitude")),
            "elevacao_m": _num(dados.get("elevation")),
        },
        "atual": {
            "medido_em": _iso(atual.get("time")),
            "temperatura": _num(atual.get("temperature_2m")),
            "sensacao": _num(atual.get("apparent_temperature")),
            "umidade": _int(atual.get("relative_humidity_2m")),
            "pressao_hpa": _num(atual.get("pressure_msl")),
            "nuvens": _int(atual.get("cloud_cover")),
            "chuva_mm": _num(atual.get("precipitation")),
            "codigo": codigo,
            "descricao": descricao(codigo),
            "dia": atual.get("is_day") == 1,
            "vento_kmh": _num(atual.get("wind_speed_10m")),
            "vento_direcao": _int(atual.get("wind_direction_10m")),
            "rajada_kmh": _num(atual.get("wind_gusts_10m")),
        },
        "horas": [],
        "dias": [],
    }

    horario = dados.get("hourly") if isinstance(dados.get("hourly"), dict) else {}
    hora_atual = agora.timestamp() - 3600  # inclui a hora cheia em andamento
    for i, instante in enumerate(horario.get("time") or []):
        if _num(instante) is None or instante < hora_atual:
            continue
        cod = _int(_coluna(horario, "weather_code", i))
        resultado["horas"].append(
            {
                "hora": _iso(instante),
                "temperatura": _num(_coluna(horario, "temperature_2m", i)),
                "prob_chuva": _int(_coluna(horario, "precipitation_probability", i)),
                "chuva_mm": _num(_coluna(horario, "precipitation", i)),
                "codigo": cod,
                "vento_kmh": _num(_coluna(horario, "wind_speed_10m", i)),
                "rajada_kmh": _num(_coluna(horario, "wind_gusts_10m", i)),
                "cape": _num(_coluna(horario, "cape", i)),
            }
        )
        if len(resultado["horas"]) >= HORAS_PREVISAO:
            break

    diario = dados.get("daily") if isinstance(dados.get("daily"), dict) else {}
    zona = ZoneInfo(fuso)
    for i, inicio in enumerate(diario.get("time") or []):
        if _num(inicio) is None:
            continue
        cod = _int(_coluna(diario, "weather_code", i))
        resultado["dias"].append(
            {
                "data": datetime.fromtimestamp(inicio, zona).date().isoformat(),
                "codigo": cod,
                "descricao": descricao(cod),
                "maxima": _num(_coluna(diario, "temperature_2m_max", i)),
                "minima": _num(_coluna(diario, "temperature_2m_min", i)),
                "chuva_mm": _num(_coluna(diario, "precipitation_sum", i)),
                "prob_chuva": _int(_coluna(diario, "precipitation_probability_max", i)),
                "vento_max_kmh": _num(_coluna(diario, "wind_speed_10m_max", i)),
                "rajada_max_kmh": _num(_coluna(diario, "wind_gusts_10m_max", i)),
                "nascer": _iso(_coluna(diario, "sunrise", i)),
                "por": _iso(_coluna(diario, "sunset", i)),
            }
        )
    return resultado
