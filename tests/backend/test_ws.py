# SPDX-License-Identifier: GPL-3.0-or-later
"""WebSocket de tempo real e saúde dos módulos."""

import asyncio

from fastapi.testclient import TestClient

from hamstation.core.eventos import Mensagem
from hamstation.main import create_app
from hamstation.modules.base import StationModule


class Contador(StationModule):
    nome = "contador"

    async def executar(self, contexto):
        n = 0
        while True:
            n += 1
            contexto.barramento.publicar(
                Mensagem(topico="contador.valor", fonte="teste", dados={"n": n})
            )
            await asyncio.sleep(0.02)


def test_ws_envia_ola_e_eventos_assinados(settings):
    app = create_app(settings, modulos=[Contador()])
    with TestClient(app) as cliente, cliente.websocket_connect("/ws?topicos=contador.*") as ws:
        ola = ws.receive_json()
        assert ola["tipo"] == "ola" and ola["demo"] is False
        eventos = [ws.receive_json() for _ in range(3)]
    assert all(e["tipo"] == "evento" and e["topico"] == "contador.valor" for e in eventos)
    assert all(e["fonte"] == "teste" and e["natureza"] == "medido" for e in eventos)
    assert all(e["obtido_em"].endswith("Z") for e in eventos)
    app.state.engine.dispose()


def test_ws_responde_ping(settings):
    app = create_app(settings, modulos=[])
    with TestClient(app) as cliente, cliente.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"tipo": "ping"})
        assert ws.receive_json() == {"tipo": "pong"}
    app.state.engine.dispose()


def test_ws_em_modo_demonstracao(settings):
    settings = settings.model_copy(update={"demo": True})
    app = create_app(settings, modulos=[Contador()])
    with TestClient(app) as cliente, cliente.websocket_connect("/ws?topicos=contador.*") as ws:
        assert ws.receive_json()["demo"] is True
        assert ws.receive_json()["natureza"] == "simulado"
    app.state.engine.dispose()


def test_health_mostra_o_estado_dos_modulos(settings):
    app = create_app(settings)
    with TestClient(app) as cliente:
        assert cliente.get("/api/v1/health").json()["modulos"] == {"system": "ok"}
    app.state.engine.dispose()


def test_system_publica_no_ws(settings):
    app = create_app(settings)
    with TestClient(app) as cliente, cliente.websocket_connect("/ws?topicos=system.*") as ws:
        ws.receive_json()
        evento = ws.receive_json()
    assert evento["topico"] == "system.status"
    assert evento["dados"]["internet"]["online"] is True
    app.state.engine.dispose()


def test_servidor_real_tem_suporte_a_websocket():
    # O TestClient não usa o Uvicorn; sem esta biblioteca o /ws falharia no servidor real.
    import importlib.util

    assert importlib.util.find_spec("websockets") is not None
