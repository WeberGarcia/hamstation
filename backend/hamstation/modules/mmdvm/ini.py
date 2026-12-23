# SPDX-License-Identifier: GPL-3.0-or-later
"""Resumo do arquivo de configuração do MMDVMHost (MMDVM.ini), só leitura.

Serve tanto para o arquivo do MMDVMHost puro (MMDVM-Host.ini, que traz as
frequências na seção [Modem]) quanto para o do Pi-Star e do WPSD
(``/etc/mmdvmhost``, com as frequências em [Info]).

Segurança (seção 8): o resumo é montado por uma lista fechada de campos. Nada
que não esteja nela sai daqui, e por isso senhas de rede (por exemplo
``[DMR Network] Password``), usuários de MQTT e chaves nunca chegam ao
frontend nem aos logs.
"""

from __future__ import annotations

import configparser
from pathlib import Path
from typing import Any

#: Onde o arquivo costuma ficar (Pi-Star/WPSD e instalações manuais).
CAMINHOS_PADRAO = (
    Path("/etc/mmdvmhost"),
    Path("/etc/MMDVM.ini"),
    Path("/etc/MMDVM-Host.ini"),
    Path("/opt/MMDVMHost/MMDVM.ini"),
    Path("/opt/MMDVM-Host/MMDVM-Host.ini"),
)

#: Seção de cada modo e da rede correspondente.
SECOES_MODOS = {
    "DMR": ("DMR", "DMR Network"),
    "YSF": ("System Fusion", "System Fusion Network"),
    "P25": ("P25", "P25 Network"),
    "NXDN": ("NXDN", "NXDN Network"),
    "D-Star": ("D-Star", "D-Star Network"),
    "POCSAG": ("POCSAG", "POCSAG Network"),
    "FM": ("FM", "FM Network"),
}


def _texto(cp: configparser.ConfigParser, secao: str, chave: str) -> str | None:
    if not cp.has_option(secao, chave):
        return None
    valor = cp.get(secao, chave).split("#", 1)[0].strip().strip('"')
    return valor or None


def _inteiro(cp: configparser.ConfigParser, secao: str, chave: str) -> int | None:
    valor = _texto(cp, secao, chave)
    try:
        return int(valor) if valor is not None else None
    except ValueError:
        return None


def _ligado(cp: configparser.ConfigParser, secao: str) -> bool:
    return _inteiro(cp, secao, "Enable") == 1


#: Arquivo de versão do Pi-Star (INI com a seção [Pi-Star]).
PISTAR_RELEASE = Path("/etc/pistar-release")


def sistema(arquivo: Path = PISTAR_RELEASE) -> str | None:
    """Nome e versão do Pi-Star, se ele estiver instalado ("Pi-Star 4.1.5").

    Só o campo de versão é lido. O WPSD ainda não foi conferido numa placa real
    (roteiro da Fase 6d): sem o arquivo, devolve ``None`` e nada é presumido.
    """
    if not arquivo.is_file():
        return None
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        cp.read_string(arquivo.read_text(encoding="utf-8", errors="replace"))
    except (configparser.Error, OSError):
        return None
    versao = _texto(cp, "Pi-Star", "Version")
    return f"Pi-Star {versao}" if versao else "Pi-Star"


def encontrar(explicito: Path | None = None) -> Path | None:
    """O arquivo indicado, ou o primeiro dos caminhos de costume que existir."""
    if explicito is not None:
        return explicito if explicito.is_file() else None
    return next((c for c in CAMINHOS_PADRAO if c.is_file()), None)


def ler(caminho: Path) -> dict[str, Any]:
    """Resumo da configuração. Levanta ``ValueError`` se o arquivo não for um INI válido."""
    cp = configparser.ConfigParser(interpolation=None, strict=False, comment_prefixes=("#", ";"))
    cp.optionxform = str  # type: ignore[assignment,method-assign]
    try:
        cp.read_string(caminho.read_text(encoding="utf-8", errors="replace"))
    except configparser.Error as erro:
        raise ValueError(f"arquivo de configuração inválido: {erro.__class__.__name__}") from erro

    def frequencia(chave: str) -> int | None:
        return _inteiro(cp, "Info", chave) or _inteiro(cp, "Modem", chave)

    rx, tx = frequencia("RXFrequency"), frequencia("TXFrequency")
    duplex = _inteiro(cp, "General", "Duplex")
    return {
        "arquivo": str(caminho),
        "indicativo": _texto(cp, "General", "Callsign"),
        "dmr_id": _inteiro(cp, "General", "Id") or _inteiro(cp, "DMR", "Id"),
        "duplex": None if duplex is None else duplex == 1,
        "rx_hz": rx,
        "tx_hz": tx,
        "potencia": _texto(cp, "Info", "Power"),
        "cor_dmr": _inteiro(cp, "DMR", "ColorCode"),
        "porta_modem": _texto(cp, "Modem", "UARTPort") or _texto(cp, "Modem", "Port"),
        "display": _texto(cp, "General", "Display"),
        "modos": [m for m, (secao, _rede) in SECOES_MODOS.items() if _ligado(cp, secao)],
        "redes": [m for m, (_secao, rede) in SECOES_MODOS.items() if _ligado(cp, rede)],
        "log": {
            "pasta": _texto(cp, "Log", "FilePath"),
            "prefixo": _texto(cp, "Log", "FileRoot"),
            "rotacao": _inteiro(cp, "Log", "FileRotate") != 0,
        },
    }
