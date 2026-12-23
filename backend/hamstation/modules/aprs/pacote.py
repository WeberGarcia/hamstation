# SPDX-License-Identifier: GPL-3.0-or-later
"""Leitura de pacotes APRS no formato TNC2, como chegam do APRS-IS.

Uma linha é ``ORIGEM>DESTINO,CAMINHO:INFORMAÇÃO``. Só a posição interessa
à estação: as posições sem e com hora, comprimidas ou não, os objetos, os
itens e o Mic-E (a maioria dos rádios móveis). Mensagens, telemetria,
status e consultas são ignorados. Implementação própria, seguindo a
especificação APRS 1.0.1 e a errata 1.1/1.2.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

TABELAS = re.compile(r"[/\\A-Z0-9a-j]")
NAO_COMPRIMIDA = re.compile(
    r"^(\d{2})([\d ]{2})\.([\d ]{2})([NSns])(.)(\d{3})([\d ]{2})\.([\d ]{2})([EWew])(.)"
)
ALTITUDE = re.compile(r"/A=(-?\d{6})")
RUMO_VELOCIDADE = re.compile(r"^(\d{3})/(\d{3})")
CLIMA = re.compile(
    r"^(?P<dir>\d{3}|\.{3}|\s{3})/(?P<vel>\d{3}|\.{3}|\s{3})"
    r"(?:g(?P<raj>\d{3}|\.{3}|\s{3}))?(?:t(?P<t>-?\d{2,3}|\.{3}|\s{3}))?"
    r"(?:r(?:\d{3}|\.{3}|\s{3}))?(?:p(?:\d{3}|\.{3}|\s{3}))?(?:P(?:\d{3}|\.{3}|\s{3}))?"
    r"(?:h(?P<h>\d{2}|\.{2}|\s{2}))?(?:b(?P<b>\d{5}|\.{5}|\s{5}))?"
)


@dataclass(frozen=True)
class Posicao:
    origem: str
    #: Nome do objeto ou item; vazio para a própria estação.
    nome: str
    lat: float
    lon: float
    tabela: str
    simbolo: str
    comentario: str
    tipo: str  # "estacao", "objeto" ou "item"
    via: str  # quem pôs o pacote na internet (igate) ou "internet"
    vivo: bool = True  # objetos e itens podem ser apagados
    rumo: int | None = None
    velocidade_kmh: float | None = None
    altitude_m: float | None = None
    #: Estação meteorológica: temperatura (°C), umidade (%), pressão (hPa) e vento (km/h).
    clima: dict | None = None

    @property
    def chave(self) -> str:
        return self.nome or self.origem

    def como_dict(self) -> dict:
        return asdict(self)


#: Ambiguidade de posição: com n dígitos trocados por espaço, o tamanho da área em minutos.
PASSO_AMBIGUIDADE = {0: 0.0, 1: 0.1, 2: 1.0, 3: 10.0, 4: 60.0}


def _graus(graus: str, minutos: str, centesimos: str, lado: str) -> float:
    # Os espaços valem zero, e a posição fica no meio da área ambígua.
    espacos = (minutos + centesimos).count(" ")
    minutos_valor = float(f"{minutos}.{centesimos}".replace(" ", "0"))
    minutos_valor += PASSO_AMBIGUIDADE.get(espacos, 0.0) / 2
    valor = int(graus) + minutos_valor / 60
    return -valor if lado.upper() in "SW" else valor


def _nao_comprimida(texto: str) -> tuple[float, float, str, str, str] | None:
    m = NAO_COMPRIMIDA.match(texto)
    if m is None or not TABELAS.fullmatch(m[5]):
        return None
    lat = _graus(m[1], m[2], m[3], m[4])
    lon = _graus(m[6], m[7], m[8], m[9])
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon, m[5], m[10], texto[19:]


def _base91(texto: str) -> int:
    valor = 0
    for c in texto:
        valor = valor * 91 + (ord(c) - 33)
    return valor


def _comprimida(texto: str) -> tuple[float, float, str, str, str, dict] | None:
    if len(texto) < 13 or not TABELAS.fullmatch(texto[0]):
        return None
    if any(not 33 <= ord(c) <= 123 for c in texto[1:9]):
        return None
    lat = 90 - _base91(texto[1:5]) / 380926
    lon = -180 + _base91(texto[5:9]) / 190463
    extras: dict = {}
    c, s, t = texto[10], texto[11], texto[12]
    if c != " " and 33 <= ord(c) <= 123:
        tipo = ord(t) - 33
        if (tipo >> 3) & 3 == 2:  # origem NMEA GGA: altitude
            extras["altitude_m"] = round(1.002 ** _base91(c + s) * 0.3048, 1)
        elif "!" <= c <= "z":
            extras["rumo"] = (ord(c) - 33) * 4
            extras["velocidade_kmh"] = round((1.08 ** (ord(s) - 33) - 1) * 1.852, 1)
    tabela = texto[0]
    if tabela in "abcdefghij":
        tabela = str("abcdefghij".index(tabela))  # sobreposição numérica
    return lat, lon, tabela, texto[9], texto[13:], extras


def _posicao(texto: str) -> tuple[float, float, str, str, str, dict] | None:
    if texto[:1].isdigit():
        lida = _nao_comprimida(texto)
        if lida is None:
            return None
        lat, lon, tabela, simbolo, resto = lida
        extras: dict = {}
        m = RUMO_VELOCIDADE.match(resto)
        if m and simbolo != "_":
            rumo, nos = int(m[1]), int(m[2])
            if 0 < rumo <= 360:
                extras["rumo"] = rumo % 360
            extras["velocidade_kmh"] = round(nos * 1.852, 1)
            resto = resto[7:]
        return lat, lon, tabela, simbolo, resto, extras
    return _comprimida(texto)


def _mic_e(destino: str, info: str) -> tuple[float, float, str, str, str, dict] | None:
    destino = destino.split("-")[0]
    if len(destino) != 6 or len(info) < 9:
        return None
    digitos = []
    for c in destino:
        if c.isdigit():
            digitos.append(c)
        elif "A" <= c <= "J":
            digitos.append(str(ord(c) - ord("A")))
        elif "P" <= c <= "Y":
            digitos.append(str(ord(c) - ord("P")))
        elif c in "KLZ":
            digitos.append(" ")
        else:
            return None
    norte = "P" <= destino[3] <= "Z"
    desvio = "P" <= destino[4] <= "Z"
    oeste = "P" <= destino[5] <= "Z"
    d = "".join(digitos)
    lat = _graus(d[0:2].replace(" ", "0"), d[2:4], d[4:6], "N" if norte else "S")

    graus = ord(info[1]) - 28 + (100 if desvio else 0)
    if 180 <= graus <= 189:
        graus -= 80
    elif 190 <= graus <= 199:
        graus -= 190
    minutos = ord(info[2]) - 28
    if minutos >= 60:
        minutos -= 60
    centesimos = ord(info[3]) - 28
    if not (0 <= graus <= 179 and 0 <= minutos <= 59 and 0 <= centesimos <= 99):
        return None
    lon = graus + (minutos + centesimos / 100) / 60
    lon = -lon if oeste else lon

    sp, dc, se = (ord(c) - 28 for c in info[4:7])
    velocidade = sp * 10 + dc // 10
    if velocidade >= 800:
        velocidade -= 800
    rumo = (dc % 10) * 100 + se
    if rumo >= 400:
        rumo -= 400
    extras: dict = {"velocidade_kmh": round(velocidade * 1.852, 1)}
    if 0 < rumo <= 360:
        extras["rumo"] = rumo % 360
    simbolo, tabela = info[7], info[8]
    comentario = info[9:]
    # Altitude em base 91 seguida de "}" (metros acima de -10 km).
    m = re.search(r"(.{3})\}", comentario)
    if m and all(33 <= ord(c) <= 123 for c in m[1]):
        extras["altitude_m"] = float(_base91(m[1]) - 10000)
        comentario = comentario[: m.start()] + comentario[m.end() :]
    # Bytes de tipo de rádio no começo e no fim do comentário.
    comentario = re.sub(r"^[>\]`']", "", comentario)
    comentario = re.sub(r"(_[\"%)(0-9a-zA-Z]|=|\^|[`'][a-zA-Z0-9_ ]?)$", "", comentario)
    if not TABELAS.fullmatch(tabela):
        return None
    return lat, lon, tabela, simbolo, comentario, extras


def _numero(texto: str | None) -> int | None:
    return int(texto) if texto and texto.strip(" .") and texto.lstrip("-").isdigit() else None


def _clima(comentario: str) -> tuple[dict | None, str]:
    """Dados de uma estação meteorológica, no começo do comentário."""
    m = CLIMA.match(comentario)
    if m is None:
        return None, comentario
    dados: dict = {}
    if (t := _numero(m["t"])) is not None:
        dados["temperatura_c"] = round((t - 32) * 5 / 9, 1)
    if (h := _numero(m["h"])) is not None:
        dados["umidade_pct"] = 100 if h == 0 else h
    if (b := _numero(m["b"])) is not None:
        dados["pressao_hpa"] = round(b / 10, 1)
    if (v := _numero(m["vel"])) is not None:
        dados["vento_kmh"] = round(v * 1.609, 1)
    if (r := _numero(m["raj"])) is not None:
        dados["rajada_kmh"] = round(r * 1.609, 1)
    if (d := _numero(m["dir"])) is not None:
        dados["vento_de_graus"] = d % 360
    return (dados or None), comentario[m.end() :]


def _via(caminho: list[str]) -> str:
    """O igate: o indicativo logo depois do construtor q (qAR, qAO...)."""
    for i, parte in enumerate(caminho):
        if parte.startswith("qA") and i + 1 < len(caminho):
            return "internet" if parte in {"qAC", "qAX", "qAU", "qAI"} else caminho[i + 1]
    return "internet"


def ler(linha: str) -> Posicao | None:
    """Uma linha do APRS-IS; ``None`` se não for uma posição válida."""
    if not linha or linha.startswith("#") or ":" not in linha or ">" not in linha:
        return None
    cabecalho, info = linha.split(":", 1)
    origem, _, resto = cabecalho.partition(">")
    caminho = resto.split(",")
    destino = caminho[0]
    origem = origem.strip().upper()
    if not origem or not info:
        return None
    if info[0] == "}":  # terceiros: o pacote de dentro é o que vale
        interno = ler(info[1:])
        return None if interno is None else interno
    tipo_dado = info[0]
    nome = ""
    tipo = "estacao"
    vivo = True
    lida = None
    if tipo_dado in "!=":
        lida = _posicao(info[1:])
    elif tipo_dado in "/@":
        lida = _posicao(info[8:])
    elif tipo_dado == ";" and len(info) >= 18:
        nome, vivo, tipo = info[1:10].strip(), info[10] == "*", "objeto"
        lida = _posicao(info[18:])
    elif tipo_dado == ")":
        m = re.match(r"\)([^!_]{3,9})([!_])", info)
        if m:
            nome, vivo, tipo = m[1].strip(), m[2] == "!", "item"
            lida = _posicao(info[m.end() :])
    elif tipo_dado in "`'":
        lida = _mic_e(destino, info)
    if lida is None:
        return None
    lat, lon, tabela, simbolo, comentario, extras = lida
    if lat == 0 and lon == 0:
        return None
    if simbolo == "_":
        extras["clima"], comentario = _clima(comentario)
    altitude = ALTITUDE.search(comentario)
    if altitude:
        # Hotspots costumam mandar /A=000000: zero vale "não informado".
        if int(altitude[1]) != 0:
            extras["altitude_m"] = round(int(altitude[1]) * 0.3048, 1)
        comentario = (comentario[: altitude.start()] + comentario[altitude.end() :]).strip()
    comentario = "".join(c for c in comentario if c.isprintable()).strip()[:120]
    return Posicao(
        origem=origem,
        nome=nome,
        lat=round(lat, 5),
        lon=round(lon, 5),
        tabela=tabela,
        simbolo=simbolo,
        comentario=comentario,
        tipo=tipo,
        via=_via(caminho),
        vivo=vivo,
        **extras,
    )
