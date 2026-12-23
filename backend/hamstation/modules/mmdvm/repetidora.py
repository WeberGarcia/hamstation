# SPDX-License-Identifier: GPL-3.0-or-later
"""Regras de estação repetidora no hotspot duplex (Ato Anatel nº 3448/2026, item 10.5; ADR 0007).

Hotspot duplex é estação repetidora. O item 10.5 do Ato 3448/2026 pede:

* 10.5.1: identificação automática do indicativo a cada hora, no máximo, e
  controle e desligamento remotos;
* 10.5.2: no máximo 5 s de transmissão depois que o sinal de entrada some;
* 10.5.3: desligamento automático depois de 10 min de uso contínuo,
  reiniciado a cada pausa;
* 10.5.5: acesso aberto a todos os radioamadores, sem codificação que restrinja.

E o Ato 926/2024 (item 6.10) proíbe criptografia em voz digital.

Este módulo só **lê** o arquivo do MMDVMHost e diz o que falta: não grava nada
(gravar a configuração é o R7, que pede um ADR próprio). Os nomes das chaves
seguem o ``MMDVM.ini`` de referência do MMDVMHost; ainda precisam ser
conferidos numa placa real (roteiro de testes, D4). Só sai daqui o resultado
de cada regra, nunca o conteúdo do arquivo (senhas de rede ficam de fora).
"""

from __future__ import annotations

import configparser
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hamstation.modules.mmdvm.ini import SECOES_MODOS, _inteiro, _ligado, _texto

OK = "ok"
FALTA = "falta"
CONFERIR = "conferir"

#: Modos digitais com TXHang na própria seção (segundos de cauda depois do sinal).
MODOS_COM_TXHANG = ("DMR", "YSF", "P25", "NXDN")


@dataclass(frozen=True)
class Regra:
    regra: str
    situacao: str  # ok, falta ou conferir
    detalhe: str
    referencia: str

    def como_dict(self) -> dict[str, str]:
        return {
            "regra": self.regra,
            "situacao": self.situacao,
            "detalhe": self.detalhe,
            "referencia": self.referencia,
        }


def _ler(caminho: Path) -> configparser.ConfigParser:
    cp = configparser.ConfigParser(interpolation=None, strict=False, comment_prefixes=("#", ";"))
    cp.optionxform = str  # type: ignore[assignment,method-assign]
    try:
        cp.read_string(caminho.read_text(encoding="utf-8", errors="replace"))
    except configparser.Error as erro:
        raise ValueError(f"arquivo de configuração inválido: {erro.__class__.__name__}") from erro
    return cp


def _identificacao(cp: configparser.ConfigParser, modos: list[str]) -> Regra:
    ref = "Ato 3448/2026, item 10.5.1"
    nome = "Identificação automática a cada 1 hora, no máximo"
    ligado = _ligado(cp, "CW Id")
    tempo = _inteiro(cp, "CW Id", "Time")
    if "FM" in modos:
        tempo_fm = _inteiro(cp, "FM", "CallsignTime")
        if tempo_fm is not None and not 0 < tempo_fm <= 60:
            return Regra(nome, FALTA, f"[FM] CallsignTime={tempo_fm} min: use até 60", ref)
    if not ligado:
        return Regra(nome, FALTA, "[CW Id] desligado: ponha Enable=1 e Time de até 60 min", ref)
    if tempo is None:
        return Regra(nome, CONFERIR, "[CW Id] ligado, sem Time: confira o padrão do MMDVMHost", ref)
    if not 0 < tempo <= 60:
        return Regra(nome, FALTA, f"[CW Id] Time={tempo} min: use até 60", ref)
    return Regra(nome, OK, f"[CW Id] a cada {tempo} min", ref)


def _cauda(cp: configparser.ConfigParser, modos: list[str]) -> Regra:
    ref = "Ato 3448/2026, item 10.5.2"
    nome = "No máximo 5 s de transmissão depois do sinal de entrada"
    secoes = {m: SECOES_MODOS[m][0] for m in modos}
    acima, sem_valor, lidos = [], [], []
    for modo, secao in secoes.items():
        chave = "HangTime" if modo == "FM" else "TXHang" if modo in MODOS_COM_TXHANG else None
        if chave is None:
            continue
        valor = _inteiro(cp, secao, chave)
        if valor is None:
            sem_valor.append(f"[{secao}] {chave}")
        elif valor > 5:
            acima.append(f"[{secao}] {chave}={valor} s")
        else:
            lidos.append(f"{modo} {valor} s")
    if acima:
        return Regra(nome, FALTA, "acima de 5 s: " + ", ".join(acima), ref)
    if sem_valor:
        return Regra(
            nome, CONFERIR, "sem valor (vale o padrão do MMDVMHost): " + ", ".join(sem_valor), ref
        )
    if not lidos:
        return Regra(nome, CONFERIR, "nenhum modo com tempo de cauda ligado", ref)
    return Regra(nome, OK, ", ".join(lidos), ref)


def _timeout(cp: configparser.ConfigParser, modos: list[str]) -> Regra:
    ref = "Ato 3448/2026, item 10.5.3"
    nome = "Desligamento automático em até 10 min de uso contínuo"
    valor = _inteiro(cp, "General", "Timeout")
    if "FM" in modos:
        fm = _inteiro(cp, "FM", "Timeout")
        if fm is not None and not 0 < fm <= 600:
            return Regra(nome, FALTA, f"[FM] Timeout={fm} s: use de 1 a 600", ref)
    if valor is None:
        return Regra(nome, CONFERIR, "[General] Timeout sem valor: ponha até 600 s", ref)
    if not 0 < valor <= 600:
        motivo = "desligado" if valor == 0 else f"{valor} s"
        return Regra(nome, FALTA, f"[General] Timeout {motivo}: use de 1 a 600 s", ref)
    return Regra(nome, OK, f"[General] Timeout={valor} s", ref)


def _acesso(cp: configparser.ConfigParser, modos: list[str]) -> Regra:
    ref = "Ato 3448/2026, item 10.5.5"
    nome = "Acesso aberto a todos os radioamadores"
    restricoes = []
    for modo in modos:
        secao = SECOES_MODOS[modo][0]
        if _inteiro(cp, secao, "SelfOnly") == 1:
            restricoes.append(f"[{secao}] SelfOnly=1")
        if _texto(cp, secao, "WhiteList"):
            restricoes.append(f"[{secao}] WhiteList")
    if restricoes:
        return Regra(
            nome, FALTA, "acesso restrito por " + ", ".join(restricoes) + ": libere o acesso", ref
        )
    return Regra(nome, OK, "nenhuma restrição de acesso encontrada", ref)


def _remoto() -> Regra:
    return Regra(
        "Controle e desligamento remotos",
        OK,
        "parada rápida do HamStation Hub, pela tela e pela rede local",
        "Ato 3448/2026, item 10.5.1",
    )


def _criptografia() -> Regra:
    return Regra(
        "Sem criptografia em voz digital",
        OK,
        "o MMDVMHost não cifra a voz; não use criptografia nos rádios que acessam o hotspot",
        "Ato 926/2024, item 6.10",
    )


def conferir(caminho: Path) -> dict[str, Any]:
    """Confere as regras de repetidora no arquivo do MMDVMHost.

    Levanta ``ValueError`` se o arquivo não for um INI válido.
    """
    cp = _ler(caminho)
    duplex = _inteiro(cp, "General", "Duplex")
    modos = [m for m, (secao, _rede) in SECOES_MODOS.items() if _ligado(cp, secao)]
    if duplex != 1:
        return {
            "aplica": False,
            "motivo": "hotspot simplex (IVG): as regras de repetidora não se aplicam",
            "modos": modos,
            "regras": [],
            "faltando": 0,
        }
    regras = [
        _identificacao(cp, modos),
        _cauda(cp, modos),
        _timeout(cp, modos),
        _acesso(cp, modos),
        _remoto(),
        _criptografia(),
    ]
    return {
        "aplica": True,
        "motivo": None,
        "modos": modos,
        "regras": [r.como_dict() for r in regras],
        "faltando": sum(r.situacao == FALTA for r in regras),
    }
