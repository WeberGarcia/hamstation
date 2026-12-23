# SPDX-License-Identifier: GPL-3.0-or-later
"""Imitação da BrandMeister para os testes da interface.

Na mesma porta:

* ``/lh/socket.io/`` (WebSocket) faz o aperto de mão do Socket.IO 4 e, depois
  do ``join``, envia os pacotes de tests/backend/dados/brandmeister/lh.txt
  (estrutura real, indicativos fictícios) com os horários trazidos para agora;
* ``/v2/talkgroup`` devolve os nomes dos talkgroups de talkgroup.json.

Uso: python brandmeister_falso.py <porta> <pasta com lh.txt e talkgroup.json>
"""

import asyncio
import json
import sys
import time
from http import HTTPStatus
from pathlib import Path

from websockets.asyncio.server import serve
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Response

PASTA = Path(sys.argv[2])
ABERTURA = '0{"sid":"falso","upgrades":[],"pingInterval":25000,"pingTimeout":20000}'


def pacotes() -> list[str]:
    """Os pacotes do arquivo, com os horários deslocados para terminar agora."""
    linhas = [json.loads(x[2:]) for x in (PASTA / "lh.txt").read_text().splitlines() if x]
    cargas = [json.loads(evento["payload"]) for _, evento in linhas]
    delta = int(time.time()) - 5 - max(max(c["Start"], c["Stop"]) for c in cargas)
    saida = []
    for (nome, evento), carga in zip(linhas, cargas, strict=True):
        carga["Start"] += delta
        if carga["Stop"]:
            carga["Stop"] += delta
        evento = {**evento, "payload": json.dumps(carga)}
        saida.append("42" + json.dumps([nome, evento]))
    return saida


def http(conexao, pedido):
    if pedido.path.startswith("/v2/talkgroup"):
        corpo = (PASTA / "talkgroup.json").read_bytes()
        tipo = {"Content-Type": "application/json", "Content-Length": str(len(corpo))}
        cabecalhos = Headers(tipo)
        return Response(HTTPStatus.OK, "OK", cabecalhos, corpo)
    if not pedido.path.startswith("/lh/socket.io/"):
        return conexao.respond(HTTPStatus.NOT_FOUND, "não encontrado\n")
    return None


async def sessao(ws):
    try:
        await ws.send(ABERTURA)
        async for mensagem in ws:
            if mensagem.startswith("42") and "join" in mensagem:
                for pacote in pacotes():
                    await ws.send(pacote)
                    await asyncio.sleep(0.1)
            elif mensagem == "40":
                await ws.send('40{"sid":"falso"}')
    except ConnectionClosed:
        pass  # a estação fechou (fim dos testes)


async def principal() -> None:
    async with serve(sessao, "127.0.0.1", int(sys.argv[1]), process_request=http) as servidor:
        await servidor.serve_forever()


if __name__ == "__main__":
    asyncio.run(principal())
