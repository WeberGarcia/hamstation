# SPDX-License-Identifier: GPL-3.0-or-later
"""Brilho da tela (luz de fundo em /sys/class/backlight)."""

import pytest
from fastapi.testclient import TestClient

from hamstation.core.tela import SemPermissao, Tela
from hamstation.main import create_app


@pytest.fixture
def backlight(tmp_path):
    pasta = tmp_path / "backlight" / "11-0045"
    pasta.mkdir(parents=True)
    (pasta / "max_brightness").write_text("255\n")
    (pasta / "brightness").write_text("255\n")
    return pasta


def test_sem_luz_de_fundo_nao_ha_controle(tmp_path):
    estado = Tela(tmp_path / "nao-existe").estado()
    assert estado.disponivel is False
    assert estado.brilho is None


def test_le_e_grava_o_brilho_em_percentual(backlight):
    tela = Tela(backlight.parent)
    assert tela.estado().brilho == 100
    assert tela.estado().dispositivo == "11-0045"
    estado = tela.definir_brilho(50)
    assert (backlight / "brightness").read_text().strip() == "128"
    assert estado.brilho == 50


def test_nunca_apaga_a_tela_por_completo(backlight):
    tela = Tela(backlight.parent)
    assert tela.definir_brilho(0).brilho == 10
    assert int((backlight / "brightness").read_text()) > 0


def test_sem_permissao_explica_o_que_fazer(backlight, monkeypatch):
    def recusar(*_args, **_kwargs):
        raise PermissionError("negado")

    monkeypatch.setattr("pathlib.Path.write_text", recusar)
    with pytest.raises(SemPermissao, match="udev"):
        Tela(backlight.parent).definir_brilho(40)


def test_api_de_brilho(settings, backlight, na_estacao):
    settings.backlight_dir = backlight.parent
    app = create_app(settings)
    with TestClient(app, **na_estacao) as cliente:
        assert cliente.get("/api/v1/tela").json()["disponivel"] is True
        resposta = cliente.put("/api/v1/tela/brilho", json={"brilho": 30})
        assert resposta.json()["brilho"] == 30
        # Abaixo do mínimo, a API recusa em vez de apagar a tela.
        assert cliente.put("/api/v1/tela/brilho", json={"brilho": 5}).status_code == 422
    app.state.engine.dispose()


def test_api_sem_controle_de_brilho(settings, tmp_path, na_estacao):
    settings.backlight_dir = tmp_path / "nada"
    app = create_app(settings)
    with TestClient(app, **na_estacao) as cliente:
        assert cliente.get("/api/v1/tela").json()["disponivel"] is False
        assert cliente.put("/api/v1/tela/brilho", json={"brilho": 50}).status_code == 409
    app.state.engine.dispose()
