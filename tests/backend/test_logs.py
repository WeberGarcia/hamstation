# SPDX-License-Identifier: GPL-3.0-or-later
"""Logs estruturados: arquivo JSON, rotação e segredos mascarados."""

import json
import logging

import structlog

from hamstation.core.logs import MASCARA, configurar_logs


def _fechar_handlers():
    for handler in list(logging.getLogger().handlers):
        logging.getLogger().removeHandler(handler)
        handler.close()


def test_log_em_json_com_segredos_mascarados(tmp_path):
    configurar_logs("INFO", tmp_path)
    try:
        structlog.get_logger("teste").info(
            "conectando", rede="BrandMeister", hotspot_password="abc123", api_key="xyz"
        )
    finally:
        _fechar_handlers()

    linha = (tmp_path / "hamstation.log").read_text(encoding="utf-8").strip().splitlines()[-1]
    evento = json.loads(linha)
    assert evento["event"] == "conectando"
    assert evento["rede"] == "BrandMeister"
    assert evento["hotspot_password"] == MASCARA
    assert evento["api_key"] == MASCARA
    assert "abc123" not in linha and "xyz" not in linha
    assert evento["timestamp"].endswith("Z")


def test_rotacao_limita_o_tamanho(tmp_path):
    configurar_logs("INFO", tmp_path, tamanho_max=2_000, arquivos_antigos=2)
    try:
        log = structlog.get_logger("teste")
        for i in range(200):
            log.info("evento", numero=i, texto="x" * 50)
    finally:
        _fechar_handlers()

    arquivos = sorted(p.name for p in tmp_path.iterdir())
    assert arquivos == ["hamstation.log", "hamstation.log.1", "hamstation.log.2"]
    assert all((tmp_path / nome).stat().st_size <= 2_500 for nome in arquivos)
