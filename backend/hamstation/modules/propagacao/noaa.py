# SPDX-License-Identifier: GPL-3.0-or-later
"""Leitura dos arquivos públicos do NOAA SWPC (Space Weather Prediction Center).

Os formatos mudam de tempos em tempos (em 2026 vários produtos passaram de
"lista de listas com cabeçalho" para "lista de objetos"), então cada leitor
aceita as duas formas e ignora campos que não conhece.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from hamstation.core.http import ErroFonte

FONTE = "NOAA SWPC"


def registros(dados: Any) -> list[dict[str, Any]]:
    """Normaliza para uma lista de dicionários."""
    if isinstance(dados, dict):
        return [dados]
    if not isinstance(dados, list) or not dados:
        return []
    if isinstance(dados[0], list):  # formato antigo: primeira linha é o cabeçalho
        cabecalho = [str(c) for c in dados[0]]
        return [dict(zip(cabecalho, linha, strict=False)) for linha in dados[1:]]
    return [r for r in dados if isinstance(r, dict)]


def data_utc(valor: Any) -> datetime | None:
    if not valor:
        return None
    texto = str(valor).strip().replace(" ", "T").removesuffix("Z")
    try:
        data = datetime.fromisoformat(texto)
    except ValueError:
        return None
    return data.replace(tzinfo=UTC) if data.tzinfo is None else data.astimezone(UTC)


def numero(valor: Any) -> float | None:
    try:
        return None if valor is None or valor == "" else float(valor)
    except (TypeError, ValueError):
        return None


def _iso(data: datetime | None) -> str | None:
    return data.isoformat() if data else None


def _exigir(condicao: bool, mensagem: str) -> None:
    if not condicao:
        raise ErroFonte(f"formato inesperado: {mensagem}")


def ler_kp(dados: Any) -> dict[str, Any]:
    """Índice Kp planetário (a cada 3 h) e o índice a correspondente."""
    validos = [
        r
        for r in registros(dados)
        if numero(r.get("Kp")) is not None and data_utc(r.get("time_tag"))
    ]
    _exigir(bool(validos), "Kp sem registros")
    validos.sort(key=lambda r: data_utc(r["time_tag"]))
    ultimo = validos[-1]
    ultimas_24h = [numero(r["Kp"]) for r in validos[-8:]]
    return {
        "kp": numero(ultimo["Kp"]),
        "a": numero(ultimo.get("a_running")),
        "kp_max_24h": max(v for v in ultimas_24h if v is not None),
        "medido_em": _iso(data_utc(ultimo["time_tag"])),
    }


def ler_f107(dados: Any) -> dict[str, Any]:
    """Fluxo solar em 10,7 cm (SFI), medido em Penticton."""
    validos = [r for r in registros(dados) if numero(r.get("flux")) is not None]
    _exigir(bool(validos), "fluxo 10,7 cm ausente")
    ultimo = max(
        validos, key=lambda r: data_utc(r.get("time_tag")) or datetime.min.replace(tzinfo=UTC)
    )
    return {"sfi": numero(ultimo["flux"]), "medido_em": _iso(data_utc(ultimo.get("time_tag")))}


def _escala(bloco: Any) -> int | None:
    valor = numero(bloco.get("Scale")) if isinstance(bloco, dict) else None
    return None if valor is None else int(valor)


def ler_escalas(dados: Any) -> dict[str, Any]:
    """Escalas R (rádio), S (radiação) e G (geomagnética) de 0 a 5."""
    _exigir(isinstance(dados, dict) and isinstance(dados.get("0"), dict), "escalas sem o dia atual")
    atual = dados["0"]
    maximo = dados.get("-1", {})
    amanha = dados.get("1", {})
    medido = data_utc(f"{atual.get('DateStamp', '')}T{atual.get('TimeStamp', '00:00:00')}")
    return {
        "atual": {k: _escala(atual.get(k)) for k in ("R", "S", "G")},
        "max_24h": {k: _escala(maximo.get(k)) for k in ("R", "S", "G")},
        "previsao_amanha": {
            "r_menor_pct": numero((amanha.get("R") or {}).get("MinorProb")),
            "r_maior_pct": numero((amanha.get("R") or {}).get("MajorProb")),
            "s_pct": numero((amanha.get("S") or {}).get("Prob")),
            "g": _escala(amanha.get("G")),
        },
        "medido_em": _iso(medido),
    }


def ler_raiosx(dados: Any) -> dict[str, Any]:
    """Classe atual dos raios X (GOES) e a última erupção registrada."""
    lista = registros(dados)
    _exigir(bool(lista), "raios X sem registros")
    r = lista[-1]
    _exigir(bool(r.get("current_class") or r.get("max_class")), "raios X sem classe")
    return {
        "classe": r.get("current_class"),
        "medido_em": _iso(data_utc(r.get("current_time") or r.get("time_tag"))),
        "ultima_erupcao": {
            "classe": r.get("max_class"),
            "pico_em": _iso(data_utc(r.get("max_time"))),
            "fim_em": _iso(data_utc(r.get("end_time"))),
        },
        "satelite": r.get("satellite"),
    }


def ler_vento(magnetico: Any, velocidade: Any) -> dict[str, Any]:
    """Campo magnético interplanetário (Bt, Bz) e velocidade do vento solar."""
    mag = registros(magnetico)
    vel = registros(velocidade)
    _exigir(bool(mag) and bool(vel), "vento solar sem registros")
    m, v = mag[-1], vel[-1]
    return {
        "bt": numero(m.get("bt")),
        "bz": numero(m.get("bz_gsm")),
        "velocidade": numero(v.get("proton_speed", v.get("speed"))),
        "medido_em": _iso(data_utc(m.get("time_tag"))),
    }


def ler_manchas(dados: Any) -> dict[str, Any]:
    """Número de manchas solares do dia mais recente."""
    validos = [
        r
        for r in registros(dados)
        if numero(r.get("swpc_ssn")) is not None and data_utc(r.get("Obsdate"))
    ]
    _exigir(bool(validos), "manchas sem registros")
    ultimo = max(validos, key=lambda r: data_utc(r["Obsdate"]))
    return {"ssn": int(numero(ultimo["swpc_ssn"])), "medido_em": _iso(data_utc(ultimo["Obsdate"]))}


# Séries para o histórico ----------------------------------------------------
# Cada função devolve {série: [(horário, valor), ...]} só com pontos válidos.

Pontos = dict[str, list[tuple[datetime, float]]]


def _serie(lista: list[dict[str, Any]], campo_tempo: str, campo_valor: str) -> list:
    pontos = []
    for r in lista:
        quando, valor = data_utc(r.get(campo_tempo)), numero(r.get(campo_valor))
        if quando is not None and valor is not None:
            pontos.append((quando, valor))
    return pontos


def pontos_kp(dados: Any) -> Pontos:
    return {"kp": _serie(registros(dados), "time_tag", "Kp")}


def pontos_sfi(dados: Any) -> Pontos:
    """Fluxo solar diário dos últimos 30 dias (products/10cm-flux-30-day.json)."""
    pontos = _serie(registros(dados), "time_tag", "flux")
    _exigir(bool(pontos), "fluxo de 30 dias sem registros")
    return {"sfi": pontos}


#: Manchas solares: o arquivo traz desde 1996; guardamos só os últimos anos.
DIAS_MANCHAS = 3600  # um pouco menos que a retenção, para a limpeza não brigar


def pontos_manchas(dados: Any) -> Pontos:
    pontos = _serie(registros(dados), "Obsdate", "swpc_ssn")
    if pontos:
        limite = max(p[0] for p in pontos).timestamp() - DIAS_MANCHAS * 86400
        pontos = [p for p in pontos if p[0].timestamp() >= limite]
    return {"manchas": pontos}


#: Faixa longa do GOES (0,1 a 0,8 nm), a que define a classe A, B, C, M e X.
FAIXA_LONGA = "0.1-0.8nm"


def pontos_raiosx(dados: Any) -> Pontos:
    """Fluxo de raios X em W/m² (xrays-6-hour.json e xrays-1-day.json)."""
    longa = [r for r in registros(dados) if r.get("energy") == FAIXA_LONGA]
    pontos = [p for p in _serie(longa, "time_tag", "flux") if p[1] > 0]
    _exigir(bool(pontos), "raios X sem a faixa 0,1-0,8 nm")
    return {"raiosx": pontos}


def _ativos(dados: Any) -> list[dict[str, Any]]:
    """Nos arquivos RTSW há vários satélites; só o marcado como ativo vale."""
    return [r for r in registros(dados) if r.get("active") is True]


def pontos_vento_rtsw(magnetico: Any, plasma: Any) -> Pontos:
    """Último dia do vento solar, minuto a minuto (json/rtsw/*_1m.json)."""
    mag, vel = _ativos(magnetico), _ativos(plasma)
    _exigir(bool(mag) or bool(vel), "vento solar sem satélite ativo")
    return {
        "bt": _serie(mag, "time_tag", "bt"),
        "bz": _serie(mag, "time_tag", "bz_gsm"),
        "velocidade": _serie(vel, "time_tag", "proton_speed"),
    }


def pontos_vento_resumo(magnetico: Any, velocidade: Any) -> Pontos:
    """O ponto mais recente dos resumos, consultados a cada 5 minutos."""
    mag, vel = registros(magnetico), registros(velocidade)
    return {
        "bt": _serie(mag[-1:], "time_tag", "bt"),
        "bz": _serie(mag[-1:], "time_tag", "bz_gsm"),
        "velocidade": _serie(
            vel[-1:], "time_tag", "proton_speed" if "proton_speed" in (vel or [{}])[-1] else "speed"
        ),
    }


# DRAP: absorção na região D -------------------------------------------------


def _mensagem(linhas: list[str], rotulo: str) -> str | None:
    for linha in linhas:
        if linha.lstrip("# ").startswith(rotulo):
            valor = linha.split(":", 1)[1].strip()
            return valor or None
    return None


def ler_drap(texto: Any, local: tuple[float, float] | None = None) -> dict[str, Any]:
    """Tabela global do DRAP (text/drap_global_frequencies.txt).

    Cada célula é a maior frequência, em MHz, com absorção de 1 dB ou mais
    na região D. Zero em todo o mapa significa HF sem absorção extra.
    """
    _exigir(isinstance(texto, str) and "|" in texto, "DRAP sem tabela")
    linhas = texto.splitlines()
    cabecalho = [linha for linha in linhas if linha.startswith("#")]
    longitudes: list[float] = []
    grade: list[tuple[float, list[float]]] = []
    for linha in linhas:
        if linha.startswith("#") or not linha.strip() or set(linha.strip()) == {"-"}:
            continue
        if "|" in linha:
            lat, valores = linha.split("|", 1)
            try:
                grade.append((float(lat), [float(v) for v in valores.split()]))
            except ValueError:
                continue
        elif not longitudes:
            try:
                longitudes = [float(v) for v in linha.split()]
            except ValueError:
                continue
    _exigir(bool(grade) and bool(longitudes), "DRAP sem latitudes ou longitudes")
    valido = next((c for c in cabecalho if "Valid At" in c), "")
    data = data_utc(valido.split(":", 1)[1].replace("UTC", "").strip()) if valido else None

    local_mhz = None
    if local is not None:
        lat, lon = local
        _, linha = min(grade, key=lambda g: abs(g[0] - lat))
        coluna = min(range(len(longitudes)), key=lambda i: abs(longitudes[i] - lon))
        local_mhz = linha[coluna] if coluna < len(linha) else None

    return {
        "max_mhz": max(max(v) for _, v in grade if v),
        "local_mhz": local_mhz,
        "mensagem_raiosx": _mensagem(cabecalho, "X-RAY Message"),
        "mensagem_protons": _mensagem(cabecalho, "Proton Message"),
        "recuperacao": _mensagem(cabecalho, "Estimated Recovery Time"),
        "medido_em": _iso(data),
    }
