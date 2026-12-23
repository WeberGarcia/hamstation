# SPDX-License-Identifier: GPL-3.0-or-later
"""Canais do hotspot pela canalização da Anatel (seção 16.1; ADR 0007).

O hotspot só transmite em canal do plano da Anatel (Ato nº 926/2024):

* **simplex** é IVG (Internet Voice Gateway, Tabela LIII): RX e TX no mesmo
  canal, ``Fn = F1 + BW x (n - 1)``;
* **duplex** é estação repetidora (Tabela LII): a repetidora recebe em
  ``Fn = F1 + BW x (n - 1)`` e transmite em ``F'n = Fn + ED``. Nas linhas com a
  Nota 18 (``fn_e_tx``) é o contrário: ``Fn`` é a transmissão.

A tabela é um arquivo versionado. O HamStation Hub traz a sua
(``hamstation/dados/faixas-hotspot.json``); o operador pode pôr outra em
``<data_dir>/faixas-hotspot.json``, que tem prioridade. Nenhuma frequência é
aceita enquanto o operador não confirmar que conferiu a versão em uso com a
regulamentação vigente. A confirmação fica em ``<data_dir>/faixas-validacao.json``
e perde o valor se a versão mudar.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from typing import Any

from hamstation.core.arquivos import gravar_atomico

NOME_TABELA = "faixas-hotspot.json"
NOME_VALIDACAO = "faixas-validacao.json"


@dataclass(frozen=True)
class Canal:
    modo: str  # "simplex" ou "duplex"
    faixa: str
    n: int
    rx_hz: int
    tx_hz: int
    plano: str  # primeiro canal do plano, para distinguir os três planos de 2 m
    fonte: str

    @property
    def nome(self) -> str:
        tipo = "IVG" if self.modo == "simplex" else "repetidora"
        return f"{self.faixa}, canal {self.n} de {tipo} (plano {self.plano})"

    def como_dict(self) -> dict[str, Any]:
        return {
            "modo": self.modo,
            "faixa": self.faixa,
            "n": self.n,
            "rx_hz": self.rx_hz,
            "tx_hz": self.tx_hz,
            "plano": self.plano,
            "fonte": self.fonte,
            "nome": self.nome,
        }


@dataclass(frozen=True)
class Verificacao:
    aceita: bool
    motivo: str | None
    canal: Canal | None = None
    avisos: list[str] = field(default_factory=list)


def _conferir_estrutura(tabela: dict[str, Any]) -> None:
    if not isinstance(tabela.get("versao"), str):
        raise ValueError("tabela de faixas sem versão")
    if not isinstance(tabela.get("simplex"), list) or not isinstance(tabela.get("duplex"), list):
        raise ValueError(
            "tabela de faixas sem as listas 'simplex' e 'duplex' (formato anterior ao ADR 0007?)"
        )
    obrigatorias = {"simplex": ("f1_hz", "bw_hz", "n"), "duplex": ("f1_hz", "ed_hz", "bw_hz", "n")}
    for modo, chaves in obrigatorias.items():
        for plano in tabela[modo]:
            if not all(isinstance(plano.get(c), int) and plano[c] > 0 for c in chaves):
                raise ValueError(f"plano {modo} inválido na tabela de faixas: {plano}")


def carregar_tabela(data_dir: Path) -> dict[str, Any]:
    local = data_dir / NOME_TABELA
    if local.is_file():
        tabela = json.loads(local.read_text(encoding="utf-8"))
        tabela["origem"] = str(local)
    else:
        tabela = json.loads(files("hamstation.dados").joinpath(NOME_TABELA).read_text("utf-8"))
        tabela["origem"] = "tabela do HamStation Hub"
    _conferir_estrutura(tabela)
    return tabela


def validacao(data_dir: Path, tabela: dict[str, Any]) -> dict[str, Any] | None:
    """A confirmação do operador, se for da versão em uso."""
    caminho = data_dir / NOME_VALIDACAO
    if not caminho.is_file():
        return None
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    return dados if dados.get("versao") == tabela["versao"] else None


def validar(data_dir: Path, tabela: dict[str, Any], usuario: str) -> dict[str, Any]:
    dados = {
        "versao": tabela["versao"],
        "validado_em": datetime.now(UTC).isoformat(),
        "validado_por": usuario,
    }
    gravar_atomico(data_dir / NOME_VALIDACAO, json.dumps(dados, ensure_ascii=False, indent=2))
    return dados


def mhz(hz: int) -> str:
    return f"{hz / 1e6:.4f}".replace(".", ",") + " MHz"


def _plano(hz: int) -> str:
    """145015000 → "145,015"; 147000000 → "147,0" (como o Ato escreve)."""
    texto = f"{hz / 1e6:.4f}".rstrip("0")
    return (texto + "0" if texto.endswith(".") else texto).replace(".", ",")


def canais(tabela: dict[str, Any]) -> list[Canal]:
    """Todos os canais da tabela, simplex primeiro, na ordem do Ato."""
    lista: list[Canal] = []
    for p in tabela["simplex"]:
        for n in range(1, p["n"] + 1):
            hz = p["f1_hz"] + p["bw_hz"] * (n - 1)
            lista.append(Canal("simplex", p["faixa"], n, hz, hz, _plano(p["f1_hz"]), p["fonte"]))
    for p in tabela["duplex"]:
        for n in range(1, p["n"] + 1):
            fn = p["f1_hz"] + p["bw_hz"] * (n - 1)
            fn_linha = fn + p["ed_hz"]
            rx, tx = (fn_linha, fn) if p.get("fn_e_tx") else (fn, fn_linha)
            lista.append(Canal("duplex", p["faixa"], n, rx, tx, _plano(p["f1_hz"]), p["fonte"]))
    return lista


def _na_subfaixa_recusada(tabela: dict[str, Any], hz: int) -> str | None:
    for r in tabela.get("recusar", []):
        if r["inicio_hz"] <= hz <= r["fim_hz"]:
            return f"{mhz(hz)} está na {r['nome']} ({mhz(r['inicio_hz'])} a {mhz(r['fim_hz'])})"
    return None


def verificar(tabela: dict[str, Any], classe: str | None, rx_hz: int, tx_hz: int) -> Verificacao:
    """O par RX/TX é um canal do plano da Anatel permitido para a ``classe``?

    RX igual a TX é simplex (IVG); diferente, duplex (repetidora). Fora do
    plano, recusa, e diz qual é o canal mais próximo.
    """
    if classe not in ("A", "B", "C"):
        return Verificacao(False, "classe da licença não informada")
    if classe not in tabela.get("classes", ["A", "B", "C"]):
        return Verificacao(False, f"a tabela de canais não vale para a classe {classe}")
    for nome, hz in (("RX", rx_hz), ("TX", tx_hz)):
        if recusa := _na_subfaixa_recusada(tabela, hz):
            return Verificacao(False, f"{nome}: {recusa}")
    modo = "simplex" if rx_hz == tx_hz else "duplex"
    lista = [c for c in canais(tabela) if c.modo == modo]
    for c in lista:
        if c.rx_hz == rx_hz and c.tx_hz == tx_hz:
            return Verificacao(True, None, c)
    if not lista:
        return Verificacao(False, f"a tabela não tem canais {modo}")
    perto = min(lista, key=lambda c: abs(c.rx_hz - rx_hz) + abs(c.tx_hz - tx_hz))
    if modo == "simplex":
        motivo = (
            f"{mhz(rx_hz)} não é canal de IVG (simplex) do plano da Anatel; "
            f"o mais próximo é {mhz(perto.rx_hz)} ({perto.nome})"
        )
    else:
        motivo = (
            f"RX {mhz(rx_hz)} / TX {mhz(tx_hz)} não é par de canais de repetidora (duplex) "
            f"do plano da Anatel; o mais próximo é RX {mhz(perto.rx_hz)} / TX {mhz(perto.tx_hz)} "
            f"({perto.nome})"
        )
    return Verificacao(False, motivo)


def resumo(tabela: dict[str, Any]) -> dict[str, Any]:
    """O que o painel mostra: versão, fontes e a lista de canais para escolher."""
    return {
        "versao": tabela["versao"],
        "origem": tabela["origem"],
        "descricao": tabela.get("descricao"),
        "referencias": tabela.get("referencias", []),
        "classes": tabela.get("classes", ["A", "B", "C"]),
        "canais": [c.como_dict() for c in canais(tabela)],
        "recusar": tabela.get("recusar", []),
    }
