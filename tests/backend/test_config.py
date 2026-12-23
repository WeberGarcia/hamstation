# SPDX-License-Identifier: GPL-3.0-or-later
"""Configuração do servidor e cadastro da estação."""

import json
import os

import pytest
from pydantic import ValidationError

from hamstation.core import arquivos
from hamstation.core.config import (
    NOME_ARQUIVO_ESTACAO,
    Settings,
    StationConfig,
    carregar_estacao,
    salvar_estacao,
)


def test_env_antigo_com_secret_key_ainda_carrega(tmp_path, monkeypatch):
    """A HAMSTATION_SECRET_KEY nunca foi usada e saiu (S6); um .env antigo não pode quebrar."""
    env = tmp_path / ".env"
    env.write_text("HAMSTATION_SECRET_KEY=qualquer-coisa\nHAMSTATION_DEMO=true\n", encoding="utf-8")
    settings = Settings(_env_file=env)
    assert settings.demo is True and not hasattr(settings, "secret_key")


def test_servidor_escuta_so_localmente_por_padrao(settings):
    assert settings.host == "127.0.0.1"
    assert settings.demo is False


def test_host_invalido_e_recusado():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, host="meu servidor")


def test_dados_iniciais_da_estacao_e_campos_vazios():
    estacao = StationConfig()
    # Instalação nova: nada no nome de ninguém (R13).
    assert estacao.indicativo is None
    assert estacao.operador is None
    assert estacao.cidade is None
    assert estacao.pais == "Brasil"
    assert estacao.fuso_horario == "America/Sao_Paulo"
    # Nada inventado: o operador ainda não informou estes dados.
    assert estacao.dmr_id is None
    assert estacao.grid_locator is None
    assert estacao.classe_licenca is None


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("indicativo", "PY-1WEB"),
        ("fuso_horario", "Marte/Olympus"),
        ("grid_locator", "ZZ99"),
        ("classe_licenca", "D"),
        ("dmr_id", 0),
    ],
)
def test_valores_invalidos_sao_recusados(campo, valor):
    with pytest.raises(ValidationError):
        StationConfig(**{campo: valor})


def test_indicativo_vira_maiusculo():
    assert StationConfig(indicativo=" py2teste ").indicativo == "PY2TESTE"


def test_salvar_e_carregar_estacao(tmp_path):
    original = StationConfig(grid_locator="GG87", estado="RJ")
    salvar_estacao(tmp_path, original)
    assert carregar_estacao(tmp_path) == original


def test_carregar_sem_arquivo_devolve_dados_iniciais(tmp_path):
    assert carregar_estacao(tmp_path / "vazio") == StationConfig()


def test_gravacao_atomica_preserva_original_se_falhar(tmp_path, monkeypatch):
    salvar_estacao(tmp_path, StationConfig(estado="RJ"))
    caminho = tmp_path / NOME_ARQUIVO_ESTACAO
    antes = caminho.read_text(encoding="utf-8")

    def queda_de_energia(*_args):
        raise OSError("falha simulada no meio da gravação")

    monkeypatch.setattr(arquivos.os, "replace", queda_de_energia)
    with pytest.raises(OSError):
        salvar_estacao(tmp_path, StationConfig(estado="SP"))

    assert caminho.read_text(encoding="utf-8") == antes
    assert json.loads(antes)["estado"] == "RJ"
    assert os.listdir(tmp_path) == [NOME_ARQUIVO_ESTACAO], "temporário não foi limpo"
