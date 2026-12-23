# SPDX-License-Identifier: GPL-3.0-or-later
"""Preferências do APRS: raio em volta da estação e o que mostrar.

Ficam em ``aprs.json`` na pasta de dados, com gravação atômica.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field

from hamstation.core.arquivos import gravar_atomico

NOME_ARQUIVO = "aprs.json"


class PreferenciasAprs(BaseModel):
    #: Raio do filtro do APRS-IS em volta do grid da estação.
    raio_km: int = Field(default=100, ge=5, le=500)
    #: Por quanto tempo uma estação que parou de transmitir continua na lista.
    janela_min: int = Field(default=60, ge=10, le=24 * 60)
    #: Objetos e itens (repetidoras, eventos, avisos) além das estações.
    objetos: bool = True


def carregar(data_dir: Path) -> PreferenciasAprs:
    caminho = Path(data_dir) / NOME_ARQUIVO
    if not caminho.exists():
        return PreferenciasAprs()
    return PreferenciasAprs.model_validate_json(caminho.read_text(encoding="utf-8"))


def salvar(data_dir: Path, preferencias: PreferenciasAprs) -> None:
    conteudo = json.dumps(preferencias.model_dump(mode="json"), ensure_ascii=False, indent=2)
    gravar_atomico(Path(data_dir) / NOME_ARQUIVO, conteudo + "\n")
