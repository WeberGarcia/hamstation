# SPDX-License-Identifier: GPL-3.0-or-later
"""Preferências das redes digitais: o que a estação guarda dos últimos ouvidos.

Ficam em ``redes.json`` na pasta de dados, com gravação atômica.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from pydantic import BaseModel, Field, field_validator

from hamstation.core.arquivos import gravar_atomico

NOME_ARQUIVO = "redes.json"
INDICATIVO = re.compile(r"^[A-Z0-9/]{3,12}$")


class PreferenciasRedes(BaseModel):
    #: Início do DMR ID (o MCC do país): 724 = Brasil.
    prefixos_id: list[str] = Field(default_factory=lambda: ["724"])
    #: Talkgroups acompanhados, de qualquer país (724 = Brasil Nacional).
    talkgroups: list[int] = Field(default_factory=lambda: [724])
    #: Indicativos acompanhados em qualquer talkgroup.
    indicativos: list[str] = Field(default_factory=list)

    @field_validator("prefixos_id")
    @classmethod
    def _prefixos(cls, valores: list[str]) -> list[str]:
        limpos = list(dict.fromkeys(v.strip() for v in valores if v.strip()))
        if any(not v.isdigit() or len(v) > 7 for v in limpos) or len(limpos) > 10:
            raise ValueError("prefixos de DMR ID: até 10, só números (ex.: 724)")
        return limpos

    @field_validator("talkgroups")
    @classmethod
    def _talkgroups(cls, valores: list[int]) -> list[int]:
        limpos = list(dict.fromkeys(v for v in valores if 0 < v < 100_000_000))
        if len(limpos) > 50:
            raise ValueError("no máximo 50 talkgroups")
        return limpos

    @field_validator("indicativos")
    @classmethod
    def _indicativos(cls, valores: list[str]) -> list[str]:
        limpos = list(dict.fromkeys(v.strip().upper() for v in valores if v.strip()))
        invalidos = [v for v in limpos if not INDICATIVO.match(v)]
        if invalidos:
            raise ValueError(f"indicativo inválido: {invalidos[0]}")
        if len(limpos) > 100:
            raise ValueError("no máximo 100 indicativos")
        return limpos

    def interessa(self, dmr_id: int, talkgroup: int, indicativo: str) -> bool:
        return (
            talkgroup in self.talkgroups
            or indicativo in self.indicativos
            or any(str(dmr_id).startswith(p) for p in self.prefixos_id)
        )


def carregar(data_dir: Path) -> PreferenciasRedes:
    caminho = Path(data_dir) / NOME_ARQUIVO
    if not caminho.exists():
        return PreferenciasRedes()
    return PreferenciasRedes.model_validate_json(caminho.read_text(encoding="utf-8"))


def salvar(data_dir: Path, preferencias: PreferenciasRedes) -> None:
    conteudo = json.dumps(preferencias.model_dump(mode="json"), ensure_ascii=False, indent=2)
    gravar_atomico(Path(data_dir) / NOME_ARQUIVO, conteudo + "\n")
