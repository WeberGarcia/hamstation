# SPDX-License-Identifier: GPL-3.0-or-later
"""Primeira configuração e edição do cadastro da estação (R13, R5; ADR 0008)."""

from __future__ import annotations

import json

import httpx2
import pytest
from fastapi.testclient import TestClient

from hamstation.core import cidades
from hamstation.core.config import NOME_ARQUIVO_ESTACAO
from hamstation.core.geo import coordenadas_para_locator, locator_para_coordenadas
from hamstation.main import create_app

ESTACAO = ("127.0.0.1", 50000)
LAN = ("192.168.0.20", 50000)

CADASTRO = {
    "operador": "Maria Souza",
    "indicativo": "pu1abc",
    "cidade": "Guarapari",
    "estado": "Espírito Santo",
    "grid_locator": "GG99sh",
    "fuso_horario": "America/Sao_Paulo",
    "dmr_id": 7241234,
    "classe_licenca": "C",
}
ADMIN = {"nome": "maria", "senha": "senha-bem-forte-1"}


@pytest.fixture
def app(settings):
    return create_app(settings, modulos=[])


def _auditoria(app) -> list[dict]:
    return app.state.auditoria.listar(50)


def test_instalacao_nova_nao_sai_no_nome_de_ninguem(app):
    with TestClient(app, client=ESTACAO) as cliente:
        dados = cliente.get("/api/v1/config").json()
    assert dados["configurada"] is False
    assert (dados["operador"], dados["indicativo"], dados["cidade"]) == (None, None, None)


def test_primeira_configuracao_na_estacao_cria_admin_e_cadastro(app, settings):
    with TestClient(app, client=ESTACAO) as cliente:
        r = cliente.post(
            "/api/v1/estacao/primeira-configuracao",
            json={"estacao": CADASTRO, "administrador": ADMIN},
        )
        assert r.status_code == 200, r.text
        assert r.json()["acesso"]["usuario"] == "maria"
        assert r.json()["acesso"]["perfil"] == "administrador"
        dados = cliente.get("/api/v1/config").json()
    assert dados["configurada"] is True
    assert (dados["indicativo"], dados["operador"]) == ("PU1ABC", "Maria Souza")
    gravado = json.loads((settings.data_dir / NOME_ARQUIVO_ESTACAO).read_text("utf-8"))
    assert gravado["indicativo"] == "PU1ABC" and "configurada" not in gravado
    # O cadastro em uso pelos módulos é o mesmo objeto, já atualizado.
    assert app.state.estacao.indicativo == "PU1ABC"
    acoes = [(a["acao"], a["resultado"]) for a in _auditoria(app)]
    assert ("criar_administrador", "ok") in acoes and ("configurar_estacao", "ok") in acoes


def test_primeira_configuracao_pela_rede_e_recusada(app, settings):
    with TestClient(app, client=LAN) as cliente:
        r = cliente.post(
            "/api/v1/estacao/primeira-configuracao",
            json={"estacao": CADASTRO, "administrador": ADMIN},
        )
    assert r.status_code == 403 and "própria estação" in r.json()["detail"]
    assert not (settings.data_dir / NOME_ARQUIVO_ESTACAO).exists()
    assert not app.state.acesso.existe_administrador()
    assert _auditoria(app)[0]["resultado"] == "recusado"


def test_segunda_primeira_configuracao_e_recusada(app):
    with TestClient(app, client=ESTACAO) as cliente:
        corpo = {"estacao": CADASTRO, "administrador": ADMIN}
        assert cliente.post("/api/v1/estacao/primeira-configuracao", json=corpo).status_code == 200
        r = cliente.post("/api/v1/estacao/primeira-configuracao", json=corpo)
    assert r.status_code == 409


def test_sem_administrador_pede_as_credenciais(app):
    with TestClient(app, client=ESTACAO) as cliente:
        r = cliente.post("/api/v1/estacao/primeira-configuracao", json={"estacao": CADASTRO})
    assert r.status_code == 422 and "administrador" in r.json()["detail"]


def test_senha_fraca_nao_grava_nada(app, settings):
    with TestClient(app, client=ESTACAO) as cliente:
        r = cliente.post(
            "/api/v1/estacao/primeira-configuracao",
            json={"estacao": CADASTRO, "administrador": {"nome": "maria", "senha": "123"}},
        )
    assert r.status_code >= 400
    assert not (settings.data_dir / NOME_ARQUIVO_ESTACAO).exists()


@pytest.mark.parametrize(
    "campo",
    [
        {"indicativo": None},
        {"operador": ""},
        {"cidade": None},
        {"indicativo": "PU1-ABC"},
        {"grid_locator": "ZZ99"},
        {"fuso_horario": "Marte/Olympus"},
        {"classe_licenca": "D"},
    ],
)
def test_cadastro_invalido_e_recusado(app, campo):
    with TestClient(app, client=ESTACAO) as cliente:
        r = cliente.post(
            "/api/v1/estacao/primeira-configuracao",
            json={"estacao": {**CADASTRO, **campo}, "administrador": ADMIN},
        )
    assert r.status_code == 422
    assert not app.state.acesso.existe_administrador()


def test_instalacao_antiga_com_admin_e_sem_cadastro_pede_login(app):
    """Quem atualizou de uma versão sem o assistente já tem administrador."""
    app.state.acesso.criar_usuario("mariana", "senha-bem-forte-1", "administrador")
    with TestClient(app, client=ESTACAO) as cliente:
        r = cliente.post("/api/v1/estacao/primeira-configuracao", json={"estacao": CADASTRO})
        assert r.status_code == 401
        login = cliente.post(
            "/api/v1/acesso/entrar", json={"nome": "mariana", "senha": "senha-bem-forte-1"}
        ).json()
        r = cliente.post(
            "/api/v1/estacao/primeira-configuracao",
            json={"estacao": CADASTRO},
            headers={"X-CSRF-Token": login["csrf"]},
        )
    assert r.status_code == 200 and r.json()["estacao"]["indicativo"] == "PU1ABC"


def _configurada(app) -> None:
    """Faz a primeira configuração na tela da estação, com o administrador."""
    with TestClient(app, client=ESTACAO) as local:
        local.post(
            "/api/v1/estacao/primeira-configuracao",
            json={"estacao": CADASTRO, "administrador": ADMIN},
        )


def test_admin_edita_pela_rede_local_e_audita_so_os_campos(app):
    _configurada(app)
    with TestClient(app, client=LAN) as cliente:
        login = cliente.post("/api/v1/acesso/entrar", json=ADMIN).json()
        r = cliente.put(
            "/api/v1/estacao",
            json={**CADASTRO, "cidade": "Vitória", "grid_locator": "GG99tq"},
            headers={"X-CSRF-Token": login["csrf"]},
        )
    assert r.status_code == 200 and r.json()["estacao"]["cidade"] == "Vitória"
    assert app.state.estacao.cidade == "Vitória"
    edicao = _auditoria(app)[0]
    assert edicao["acao"] == "editar_estacao"
    assert sorted(edicao["detalhes"]["campos"]) == ["cidade", "grid_locator"]
    assert "Vitória" not in json.dumps(edicao)


def test_edicao_sem_login_ou_sem_csrf_e_recusada(app):
    _configurada(app)
    with TestClient(app, client=LAN) as cliente:
        assert cliente.put("/api/v1/estacao", json=CADASTRO).status_code == 401
        cliente.post("/api/v1/acesso/entrar", json=ADMIN)
        assert cliente.put("/api/v1/estacao", json=CADASTRO).status_code == 403


def test_trocar_o_cadastro_reinicia_os_modulos(app, monkeypatch):
    chamadas = []
    supervisor = app.state.supervisor

    async def parar():
        chamadas.append("parar")

    monkeypatch.setattr(supervisor, "parar", parar)
    monkeypatch.setattr(supervisor, "iniciar", lambda: chamadas.append("iniciar"))
    with TestClient(app, client=ESTACAO) as cliente:
        chamadas.clear()
        cliente.post(
            "/api/v1/estacao/primeira-configuracao",
            json={
                "estacao": {**CADASTRO, "fuso_horario": "America/Manaus"},
                "administrador": ADMIN,
            },
        )
        assert chamadas == ["parar", "iniciar"]
    assert str(app.state.alertas._fuso) == "America/Manaus"


# Busca de cidade -----------------------------------------------------------------

RESPOSTA_GEO = {
    "results": [
        {
            "name": "Guarapari",
            "latitude": -20.67182,
            "longitude": -40.49762,
            "admin1": "Espírito Santo",
            "country": "Brasil",
            "timezone": "America/Sao_Paulo",
        },
        {"name": "sem coordenadas"},
        {
            "name": "Fuso inventado",
            "latitude": 0,
            "longitude": 0,
            "timezone": "Marte/Olympus",
        },
    ]
}


def test_ler_resultados_da_geocodificacao():
    lista = cidades.ler_resultados(RESPOSTA_GEO)
    assert [c.nome for c in lista] == ["Guarapari", "Fuso inventado"]
    guarapari = lista[0]
    assert (guarapari.estado, guarapari.fuso_horario, guarapari.grid_locator) == (
        "Espírito Santo",
        "America/Sao_Paulo",
        "GG99sh",
    )
    assert lista[1].fuso_horario is None


@pytest.mark.parametrize(
    ("lat", "lon", "grid"),
    [(-22.9068, -43.1729, "GG87jc"), (51.5074, -0.1278, "IO91wm"), (0, 0, "JJ00aa")],
)
def test_coordenadas_para_locator(lat, lon, grid):
    assert coordenadas_para_locator(lat, lon) == grid
    volta = locator_para_coordenadas(grid)
    assert abs(volta[0] - lat) < 0.05 and abs(volta[1] - lon) < 0.1


def _com_geo(app, resposta) -> list:
    pedidos = []

    def servidor(pedido):
        pedidos.append(pedido)
        return resposta

    app.state.transporte_geocodificacao = httpx2.MockTransport(servidor)
    return pedidos


def test_busca_de_cidade_na_primeira_configuracao(app):
    pedidos = _com_geo(app, httpx2.Response(200, json=RESPOSTA_GEO))
    with TestClient(app, client=ESTACAO) as cliente:
        r = cliente.get("/api/v1/estacao/cidades", params={"nome": "Guarapari"})
    assert r.status_code == 200 and r.json()[0]["grid_locator"] == "GG99sh"
    # Só o nome digitado sai da estação.
    assert pedidos[0].url.params["name"] == "Guarapari"
    assert pedidos[0].url.path == "/v1/search"


def test_busca_de_cidade_pela_rede_sem_login_e_recusada(app):
    _com_geo(app, httpx2.Response(200, json=RESPOSTA_GEO))
    with TestClient(app, client=LAN) as cliente:
        assert cliente.get("/api/v1/estacao/cidades", params={"nome": "Rio"}).status_code == 403


def test_busca_de_cidade_fora_do_ar(app):
    _com_geo(app, httpx2.Response(503))
    with TestClient(app, client=ESTACAO) as cliente:
        r = cliente.get("/api/v1/estacao/cidades", params={"nome": "Guarapari"})
    assert r.status_code == 502 and "grid locator" in r.json()["detail"]


def test_primeira_configuracao_pelo_proxy_local_e_recusada(app, settings):
    """Pendência S8: atrás de um proxy na mesma máquina, o pedido não é "da estação"."""
    with TestClient(app, client=ESTACAO) as cliente:
        r = cliente.post(
            "/api/v1/estacao/primeira-configuracao",
            json={"estacao": CADASTRO, "administrador": ADMIN},
            headers={"X-Forwarded-For": "192.168.0.50"},
        )
    assert r.status_code == 403 and "própria estação" in r.json()["detail"]
    assert not (settings.data_dir / NOME_ARQUIVO_ESTACAO).exists()
