# SPDX-License-Identifier: GPL-3.0-or-later
"""WebSocket de tempo real.

Conexão: ``/ws?topicos=system.*,sistema.*`` (padrão: todos os tópicos).
Navegadores só conectam a partir da própria estação (``Origin`` igual ao ``Host``).

Mensagens do servidor (JSON):
* ``{"tipo": "ola", "versao": ..., "demo": ...}`` ao conectar;
* ``{"tipo": "evento", ...Mensagem}`` para cada evento assinado, começando
  pelo último valor conhecido de cada tópico;
* ``{"tipo": "pong"}`` em resposta a ``{"tipo": "ping"}``.

O ping/pong permite ao cliente detectar uma conexão perdida e reconectar.
"""

from __future__ import annotations

import asyncio
import contextlib

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from hamstation import __version__
from hamstation.core.eventos import Barramento, Mensagem
from hamstation.core.rede import origem_websocket_permitida

router = APIRouter()


def _como_json(mensagem: Mensagem) -> dict:
    return {"tipo": "evento", **mensagem.model_dump(mode="json")}


@router.websocket("/ws")
async def tempo_real(websocket: WebSocket, topicos: str = "*") -> None:
    barramento: Barramento = websocket.app.state.barramento
    padroes = [t.strip() for t in topicos.split(",") if t.strip()] or ["*"]
    # Uma página de outro site não pode assinar o tempo real da estação (ADR 0006).
    if not origem_websocket_permitida(
        websocket.headers.get("origin"), websocket.headers.get("host")
    ):
        await websocket.close(code=1008)
        return
    await websocket.accept()
    await websocket.send_json({"tipo": "ola", "versao": __version__, "demo": barramento.demo})

    assinatura = barramento.assinar(padroes)
    try:
        for mensagem in barramento.ultimas(padroes):
            await websocket.send_json(_como_json(mensagem))

        async def enviar() -> None:
            while True:
                await websocket.send_json(_como_json(await assinatura.fila.get()))

        async def receber() -> None:
            while True:
                pedido = await websocket.receive_json()
                if isinstance(pedido, dict) and pedido.get("tipo") == "ping":
                    await websocket.send_json({"tipo": "pong"})

        tarefas = [asyncio.create_task(enviar()), asyncio.create_task(receber())]
        try:
            await asyncio.wait(tarefas, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for tarefa in tarefas:
                tarefa.cancel()
            for tarefa in tarefas:
                with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect, ValueError):
                    await tarefa
    finally:
        barramento.cancelar(assinatura)
