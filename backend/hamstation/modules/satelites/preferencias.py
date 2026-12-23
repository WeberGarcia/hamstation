# SPDX-License-Identifier: GPL-3.0-or-later
"""Preferências dos satélites: favoritos, elevação mínima e aviso antes da passagem.

Ficam em ``satelites.json`` na pasta de dados, com gravação atômica.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field, field_validator

from hamstation.core.arquivos import gravar_atomico

NOME_ARQUIVO = "satelites.json"

#: Satélites de radioamador ativos e populares (número de catálogo NORAD):
#: ISS, SO-50, RS-44, AO-7, FO-29, IO-117 (GreenCube), AO-123 e CAS-9.
FAVORITOS_PADRAO = [25544, 27607, 44909, 7530, 24278, 53109, 61781, 50466]


class PreferenciasSatelites(BaseModel):
    favoritos: list[int] = Field(default_factory=lambda: list(FAVORITOS_PADRAO))
    #: Passagens mais baixas que isto não aparecem nem avisam (graus).
    elevacao_minima: float = Field(10.0, ge=0, le=60)
    #: Aviso antes do início de uma passagem de favorito (minutos; 0 desliga).
    aviso_minutos: int = Field(10, ge=0, le=60)

    @field_validator("favoritos")
    @classmethod
    def _favoritos(cls, valores: list[int]) -> list[int]:
        unicos = list(dict.fromkeys(v for v in valores if v > 0))
        if len(unicos) > 50:
            raise ValueError("no máximo 50 favoritos")
        return unicos


def carregar(data_dir: Path) -> PreferenciasSatelites:
    caminho = Path(data_dir) / NOME_ARQUIVO
    if not caminho.exists():
        return PreferenciasSatelites()
    return PreferenciasSatelites.model_validate_json(caminho.read_text(encoding="utf-8"))


def salvar(data_dir: Path, preferencias: PreferenciasSatelites) -> None:
    conteudo = json.dumps(preferencias.model_dump(mode="json"), ensure_ascii=False, indent=2)
    gravar_atomico(Path(data_dir) / NOME_ARQUIVO, conteudo + "\n")
