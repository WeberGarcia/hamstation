# SPDX-License-Identifier: GPL-3.0-or-later
"""Proteções de rede (ADR 0006).

* Rotas de ajuste: sem login só na tela da estação; pela rede, operador + CSRF.
* Cabeçalho Host: contra DNS rebinding.
* Origem do WebSocket: outro site não assina o tempo real.
"""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from hamstation.core.rede import HostsPermitidos, origem_websocket_permitida
from hamstation.main import create_app

ESTACAO = ("127.0.0.1", 50000)
LAN = ("192.168.0.20", 50000)
INTERNET = ("203.0.113.9", 50000)
SENHA = "senha-boa-123"

#: Toda rota que muda um ajuste da estação, com um corpo válido.
ROTAS_DE_AJUSTE = [
    ("PUT", "/api/v1/tela/brilho", {"brilho": 50}),
    ("POST", "/api/v1/alertas/lidos", {}),
    ("PUT", "/api/v1/alertas/preferencias", None),  # corpo lido do GET
    ("POST", "/api/v1/alertas/teste", None),
    ("PUT", "/api/v1/dx/procurados", None),
    ("PUT", "/api/v1/aprs/preferencias", None),
    ("PUT", "/api/v1/redes/preferencias", None),
    ("PUT", "/api/v1/satelites/preferencias", None),
]


@pytest.fixture
def app(settings):
    return create_app(settings, modulos=[])


def _corpo(cliente: TestClient, metodo: str, caminho: str, corpo):
    """Para as preferências, reaproveita o que o GET devolve (sempre válido)."""
    if corpo is None and metodo == "PUT":
        return cliente.get(caminho).json()
    return corpo


def _pedir(cliente: TestClient, metodo: str, caminho: str, corpo, headers=None):
    return cliente.request(metodo, caminho, json=corpo, headers=headers or {})


def _operador(app, origem=LAN) -> tuple[TestClient, dict[str, str]]:
    with TestClient(app, client=ESTACAO) as local:
        r = local.post(
            "/api/v1/acesso/primeiro-administrador", json={"nome": "admin", "senha": SENHA}
        )
        assert r.status_code == 200, r.text
        csrf = {"X-CSRF-Token": r.json()["csrf"], "X-Estacao": "1"}
        r = local.post(
            "/api/v1/acesso/usuarios",
            json={"nome": "operador1", "senha": SENHA, "perfil": "operador"},
            headers=csrf,
        )
        assert r.status_code == 201, r.text
    cliente = TestClient(app, client=origem)
    r = cliente.post("/api/v1/acesso/entrar", json={"nome": "operador1", "senha": SENHA})
    assert r.status_code == 200, r.text
    return cliente, {"X-CSRF-Token": r.json()["csrf"]}


# S1: rotas de ajuste --------------------------------------------------------


@pytest.mark.parametrize(("metodo", "caminho", "corpo"), ROTAS_DE_AJUSTE)
def test_rede_sem_login_e_recusada(app, metodo, caminho, corpo):
    with TestClient(app, client=LAN) as cliente:
        corpo = _corpo(cliente, metodo, caminho, corpo)
        r = _pedir(cliente, metodo, caminho, corpo, {"X-Estacao": "1"})
    assert r.status_code == 401, r.text


@pytest.mark.parametrize(("metodo", "caminho", "corpo"), ROTAS_DE_AJUSTE)
def test_estacao_sem_o_cabecalho_e_recusada(app, metodo, caminho, corpo):
    """Formulário de outro site aberto no navegador da estação: não traz X-Estacao."""
    with TestClient(app, client=ESTACAO) as cliente:
        corpo = _corpo(cliente, metodo, caminho, corpo)
        r = _pedir(cliente, metodo, caminho, corpo)
    assert r.status_code == 401, r.text


@pytest.mark.parametrize(("metodo", "caminho", "corpo"), ROTAS_DE_AJUSTE)
def test_estacao_com_o_cabecalho_passa_sem_login(app, metodo, caminho, corpo):
    with TestClient(app, client=ESTACAO) as cliente:
        corpo = _corpo(cliente, metodo, caminho, corpo)
        r = _pedir(cliente, metodo, caminho, corpo, {"X-Estacao": "1"})
    # 409 = esta máquina não tem controle de brilho; o pedido passou pelo acesso.
    assert r.status_code in (200, 409), r.text


def test_operador_pela_rede_precisa_do_csrf(app):
    cliente, csrf = _operador(app)
    with cliente:
        sem = cliente.post("/api/v1/alertas/lidos", json={})
        com = cliente.post("/api/v1/alertas/lidos", json={}, headers=csrf)
    assert sem.status_code == 403
    assert "CSRF" in sem.json()["detail"]
    assert com.status_code == 200, com.text


def test_sessao_usada_fora_da_rede_local_e_recusada(app):
    """O login de fora já é recusado; uma sessão da rede local levada para fora também."""
    na_lan, csrf = _operador(app)
    with TestClient(app, client=INTERNET, cookies=na_lan.cookies) as de_fora:
        r = de_fora.post("/api/v1/alertas/lidos", json={}, headers=csrf)
    assert r.status_code == 403
    assert "rede local" in r.json()["detail"]


def test_recusa_vem_antes_da_validacao_do_corpo(app):
    """Sem acesso, a resposta é 401, mesmo com corpo inválido (não vaza o formato)."""
    with TestClient(app, client=LAN) as cliente:
        r = cliente.put("/api/v1/tela/brilho", json={"brilho": "muito"})
    assert r.status_code == 401


def test_leitura_continua_livre(app):
    with TestClient(app, client=LAN) as cliente:
        assert cliente.get("/api/v1/alertas/preferencias").status_code == 200
        assert cliente.get("/api/v1/tela").status_code == 200


# S2: cabeçalho Host ---------------------------------------------------------


@pytest.mark.parametrize(
    "host",
    ["127.0.0.1:8000", "localhost:8000", "192.168.0.10", "[::1]:8000", "[fe80::1]", "testserver"],
)
def test_host_aceito(app, host):
    with TestClient(app) as cliente:
        r = cliente.get("/api/v1/health", headers={"Host": host})
    assert r.status_code == 200


@pytest.mark.parametrize("host", ["atacante.example", "atacante.example:8000", "localhost.evil"])
def test_host_desconhecido_e_recusado(app, host):
    with TestClient(app) as cliente:
        r = cliente.get("/api/v1/health", headers={"Host": host})
    assert r.status_code == 400


def test_websocket_com_host_desconhecido_e_recusado(app):
    with (
        TestClient(app) as cliente,
        pytest.raises(WebSocketDisconnect) as erro,
        cliente.websocket_connect("/ws", headers={"Host": "atacante.example"}),
    ):
        pass
    assert erro.value.code == 1008


def test_hosts_extras_da_configuracao():
    permitidos = HostsPermitidos(["hamstation.casa", " "], incluir_maquina=False)
    assert permitidos.aceita("HamStation.casa:8000")
    assert not permitidos.aceita("outro.casa")
    assert not permitidos.aceita(None)
    assert not permitidos.aceita("")


# S3: origem do WebSocket ----------------------------------------------------


def test_websocket_de_outro_site_e_recusado(app):
    with (
        TestClient(app) as cliente,
        pytest.raises(WebSocketDisconnect) as erro,
        cliente.websocket_connect("/ws", headers={"Origin": "https://atacante.example"}),
    ):
        pass
    assert erro.value.code == 1008


def test_websocket_da_propria_estacao_conecta(app):
    with (
        TestClient(app) as cliente,
        cliente.websocket_connect("/ws", headers={"Origin": "http://testserver"}) as ws,
    ):
        assert ws.receive_json()["tipo"] == "ola"


@pytest.mark.parametrize(
    ("origem", "host", "aceita"),
    [
        (None, "127.0.0.1:8000", True),  # script, sem navegador
        ("http://127.0.0.1:8000", "127.0.0.1:8000", True),
        ("http://localhost:5173", "localhost:5173", True),  # Vite em desenvolvimento
        ("http://127.0.0.1:9999", "127.0.0.1:8000", False),  # outra porta = outro site
        ("null", "127.0.0.1:8000", False),  # iframe isolado ou arquivo local
        ("http://atacante.example", "127.0.0.1:8000", False),
        ("http://127.0.0.1:8000", None, False),
    ],
)
def test_regra_da_origem(origem, host, aceita):
    assert origem_websocket_permitida(origem, host) is aceita


# S8: proxy na mesma máquina não ganha as exceções da estação ------------------

PROXIES = [
    {"X-Forwarded-For": "192.168.0.50"},
    {"Forwarded": "for=192.168.0.50"},
    {"X-Real-IP": "192.168.0.50"},
    {"Via": "1.1 nginx"},
    {"X-Forwarded-Host": "estacao.local"},
]


@pytest.mark.parametrize("proxy", PROXIES)
@pytest.mark.parametrize(("metodo", "caminho", "corpo"), ROTAS_DE_AJUSTE[:2])
def test_ajuste_pelo_proxy_local_e_recusado(app, proxy, metodo, caminho, corpo):
    with TestClient(app, client=ESTACAO) as cliente:
        r = _pedir(cliente, metodo, caminho, corpo, {"X-Estacao": "1", **proxy})
    assert r.status_code == 401


@pytest.mark.parametrize("proxy", PROXIES)
def test_primeiro_administrador_pelo_proxy_local_e_recusado(app, proxy):
    with TestClient(app, client=ESTACAO) as cliente:
        estado = cliente.get("/api/v1/acesso/estado", headers=proxy).json()
        assert estado["nesta_estacao"] is False
        r = cliente.post(
            "/api/v1/acesso/primeiro-administrador",
            json={"nome": "intruso", "senha": SENHA},
            headers=proxy,
        )
    assert r.status_code == 403


@pytest.mark.parametrize("proxy", PROXIES)
def test_parada_rapida_pelo_proxy_local_pede_login(app, proxy):
    with TestClient(app, client=ESTACAO) as cliente:
        r = cliente.post("/api/v1/hotspot/parar", headers={"X-Parada-Rapida": "1", **proxy})
    assert r.status_code == 401


def test_estacao_sem_proxy_continua_valendo(app):
    with TestClient(app, client=ESTACAO) as cliente:
        assert cliente.get("/api/v1/acesso/estado").json()["nesta_estacao"] is True
