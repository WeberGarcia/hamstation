# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrato comum a todos os módulos.

Um módulo é uma tarefa assíncrona de longa duração. O supervisor chama
``executar`` e, se o módulo lançar uma exceção, marca-o com falha e o
reinicia com espera progressiva, sem afetar os demais (seção 3.1).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sqlalchemy.orm import sessionmaker

    from hamstation.core.alertas import MotorAlertas
    from hamstation.core.config import Settings, StationConfig
    from hamstation.core.eventos import Barramento
    from hamstation.core.fontes import RegistroFontes
    from hamstation.core.historico import Historico


@dataclass
class Contexto:
    """O que o núcleo oferece a cada módulo."""

    barramento: Barramento
    settings: Settings
    estacao: StationConfig
    fontes: RegistroFontes
    alertas: MotorAlertas
    historico: Historico
    #: Acesso ao banco para os módulos que guardam dados próprios (spots de DX).
    sessoes: sessionmaker | None = None
    #: Controle dos serviços do hotspot (systemd ou simulado), para o módulo MMDVM.
    controle_hotspot: Any = None


class StationModule(ABC):
    #: Identificador curto, usado nos tópicos e na API (por exemplo, "system").
    nome: str
    #: Descrição para a página de estado das fontes.
    descricao: str = ""

    @abstractmethod
    async def executar(self, contexto: Contexto) -> None:
        """Laço principal do módulo. Só deve retornar quando o trabalho acabar."""
