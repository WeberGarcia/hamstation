# SPDX-License-Identifier: GPL-3.0-or-later
"""API geral: saúde e cadastro da estação."""

from fastapi.testclient import TestClient

from hamstation import __version__
from hamstation.core.config import Settings
from hamstation.main import create_app


def test_health_responde_ok(settings):
    with TestClient(create_app(settings)) as cliente:
        resposta = cliente.get("/api/v1/health")
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["status"] == "ok"
    assert dados["versao"] == __version__
    assert dados["demo"] is False
    assert dados["horario_utc"].endswith("Z")


def test_health_informa_modo_demonstracao(settings):
    settings = settings.model_copy(update={"demo": True})
    with TestClient(create_app(settings)) as cliente:
        assert cliente.get("/api/v1/health").json()["demo"] is True


def test_config_nao_expoe_parametros_do_servidor(tmp_path):
    settings = Settings(_env_file=None, data_dir=tmp_path, mmdvm_ini=tmp_path / "MMDVM.ini")
    with TestClient(create_app(settings)) as cliente:
        resposta = cliente.get("/api/v1/config")
    assert resposta.status_code == 200
    # Instalação nova: nada no nome de ninguém, e o assistente aparece (R13).
    assert resposta.json()["indicativo"] is None
    assert resposta.json()["configurada"] is False
    # Só o cadastro da estação: caminhos e parâmetros do servidor ficam de fora.
    assert tmp_path.name not in resposta.text
    assert "mmdvm" not in resposta.text.lower() and "data_dir" not in resposta.text


def test_documentacao_openapi_disponivel(settings):
    with TestClient(create_app(settings)) as cliente:
        esquema = cliente.get("/openapi.json").json()
    assert esquema["info"]["license"]["identifier"] == "GPL-3.0-or-later"
    assert "/api/v1/health" in esquema["paths"]


def test_serve_a_interface_quando_compilada(tmp_path, settings):
    pasta = tmp_path / "dist"
    pasta.mkdir()
    (pasta / "index.html").write_text("<title>HamStation Hub</title>", encoding="utf-8")
    app = create_app(settings.model_copy(update={"frontend_dir": pasta}))
    with TestClient(app) as cliente:
        assert "HamStation Hub" in cliente.get("/").text
        # A API continua acessível com a interface montada em "/".
        assert cliente.get("/api/v1/health").status_code == 200
    app.state.engine.dispose()


def test_sem_interface_compilada_a_api_funciona(tmp_path, settings):
    app = create_app(settings.model_copy(update={"frontend_dir": tmp_path / "nada"}))
    with TestClient(app) as cliente:
        assert cliente.get("/").status_code == 404
        assert cliente.get("/api/v1/health").status_code == 200
    app.state.engine.dispose()
