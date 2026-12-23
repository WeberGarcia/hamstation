# SPDX-License-Identifier: GPL-3.0-or-later
"""Logs estruturados com rotação, adequados ao microSD.

* Console legível para o desenvolvimento.
* Arquivo em JSON, uma linha por evento, com rotação por tamanho
  (padrão de 1 MB e 3 arquivos antigos). No Raspberry Pi a pasta de logs
  fica na memória (tmpfs em /run/hamstation-hub), pelo serviço instalado por
  deploy/linux/instalar.sh (Fase 7a, R1; ADR 0010).
* Qualquer campo com nome de segredo é mascarado antes de ser gravado.
"""

from __future__ import annotations

import logging
import logging.handlers
from pathlib import Path
from typing import Any

import structlog

PALAVRAS_SECRETAS = ("password", "senha", "secret", "token", "key", "chave", "authorization")
MASCARA = "***"


def mascarar_segredos(_logger: Any, _metodo: str, evento: dict[str, Any]) -> dict[str, Any]:
    """Processador do structlog que esconde valores de campos sensíveis."""
    for campo in list(evento):
        if any(palavra in campo.lower() for palavra in PALAVRAS_SECRETAS):
            evento[campo] = MASCARA
    return evento


def configurar_logs(
    nivel: str = "INFO",
    pasta: Path | None = None,
    tamanho_max: int = 1_000_000,
    arquivos_antigos: int = 3,
) -> None:
    """Configura o logging da aplicação. Pode ser chamada mais de uma vez."""
    pre_processadores: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        mascarar_segredos,
    ]

    raiz = logging.getLogger()
    for handler in list(raiz.handlers):
        raiz.removeHandler(handler)
        handler.close()
    raiz.setLevel(nivel)

    console = logging.StreamHandler()
    console.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=pre_processadores,
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.dev.ConsoleRenderer(colors=False),
            ],
        )
    )
    raiz.addHandler(console)

    if pasta is not None:
        pasta = Path(pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        arquivo = logging.handlers.RotatingFileHandler(
            pasta / "hamstation.log",
            maxBytes=tamanho_max,
            backupCount=arquivos_antigos,
            encoding="utf-8",
        )
        arquivo.setFormatter(
            structlog.stdlib.ProcessorFormatter(
                foreign_pre_chain=pre_processadores,
                processors=[
                    structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                    structlog.processors.JSONRenderer(ensure_ascii=False),
                ],
            )
        )
        raiz.addHandler(arquivo)

    structlog.configure(
        processors=[
            *pre_processadores,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=False,
    )
