# SPDX-License-Identifier: GPL-3.0-or-later
"""Testes da entrega 1a: o pacote existe e a licença está correta."""

import re
from importlib.metadata import metadata
from pathlib import Path

import hamstation

RAIZ = Path(__file__).resolve().parents[2]


def test_versao_segue_pep440():
    assert re.fullmatch(r"\d+\.\d+\.\d+(\.dev\d+|a\d+|b\d+|rc\d+)?", hamstation.__version__)


def test_licenca_declarada_e_gpl3_ou_posterior():
    assert metadata("hamstation-station")["License-Expression"] == "GPL-3.0-or-later"


def test_arquivo_license_e_o_texto_da_gpl3():
    texto = (RAIZ / "LICENSE").read_text(encoding="utf-8")
    assert "GNU GENERAL PUBLIC LICENSE" in texto
    assert "Version 3, 29 June 2007" in texto


def test_arquivos_de_creditos_existem():
    for nome in ("NOTICE", "THIRD_PARTY_LICENSES"):
        assert (RAIZ / nome).read_text(encoding="utf-8").strip(), f"{nome} vazio ou ausente"


def test_env_example_nao_contem_segredos_e_escuta_local():
    texto = (RAIZ / ".env.example").read_text(encoding="utf-8")
    assert "HAMSTATION_HOST=127.0.0.1" in texto
    for linha in texto.splitlines():
        if linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        if any(p in chave for p in ("PASSWORD", "SENHA", "TOKEN", "KEY", "SECRET")):
            assert valor.strip() == "", f"{chave} deve vir vazio no exemplo"


def test_env_real_nao_e_versionado():
    assert ".env" in (RAIZ / ".gitignore").read_text(encoding="utf-8").splitlines()
