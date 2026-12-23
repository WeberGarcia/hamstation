# SPDX-License-Identifier: GPL-3.0-or-later
"""Proteções de rede: cabeçalho Host e origem do WebSocket (ADR 0006).

* **Host:** contra DNS rebinding. Um site de fora pode fazer o próprio nome
  apontar para 127.0.0.1 ou para o IP da estação; o navegador então manda
  pedidos "do mesmo site" para a estação, mas com o nome do atacante no
  cabeçalho Host. Só são aceitos endereços IP, ``localhost``, o nome desta
  máquina (com e sem ``.local``) e os nomes de ``HAMSTATION_HOSTS_PERMITIDOS``.
* **Origem do WebSocket:** o navegador não aplica a política de mesma origem
  ao WebSocket. Uma página de outro site só recebe o tempo real se a origem
  dela for a própria estação (``Origin`` igual ao ``Host``).
"""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Iterable
from urllib.parse import urlsplit

from starlette.types import ASGIApp, Receive, Scope, Send


def _sem_porta(host: str) -> str:
    """``[::1]:8000`` → ``::1``; ``estacao.local:8000`` → ``estacao.local``."""
    host = host.strip().lower()
    if host.startswith("["):
        return host[1 : host.find("]")] if "]" in host else host
    if host.count(":") == 1:
        return host.split(":", 1)[0]
    return host  # IPv6 sem colchetes ou nome sem porta


def _eh_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def nomes_desta_maquina() -> set[str]:
    nome = socket.gethostname().strip().lower()
    return {nome, f"{nome}.local"} if nome else set()


class HostsPermitidos:
    def __init__(self, extras: Iterable[str] = (), incluir_maquina: bool = True):
        self.nomes = {"localhost"} | {e.strip().lower() for e in extras if e.strip()}
        if incluir_maquina:
            self.nomes |= nomes_desta_maquina()

    def aceita(self, host: str | None) -> bool:
        if not host:
            return False
        nome = _sem_porta(host)
        return _eh_ip(nome) or nome in self.nomes


def _cabecalho(scope: Scope, nome: bytes) -> str | None:
    for chave, valor in scope.get("headers", []):
        if chave == nome:
            return valor.decode("latin-1")
    return None


class ConferirHost:
    """Middleware ASGI: recusa HTTP (400) e WebSocket (1008) com Host desconhecido."""

    def __init__(self, app: ASGIApp, permitidos: HostsPermitidos):
        self.app = app
        self.permitidos = permitidos

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket") or self.permitidos.aceita(
            _cabecalho(scope, b"host")
        ):
            await self.app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        corpo = b"Host nao permitido. Veja HAMSTATION_HOSTS_PERMITIDOS."
        await send(
            {
                "type": "http.response.start",
                "status": 400,
                "headers": [
                    (b"content-type", b"text/plain; charset=utf-8"),
                    (b"content-length", str(len(corpo)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": corpo})


def origem_websocket_permitida(origem: str | None, host: str | None) -> bool:
    """Sem ``Origin`` não é navegador (scripts e testes). Com ele, só a própria estação."""
    if origem is None:
        return True
    if not host:
        return False
    return urlsplit(origem).netloc.lower() == host.strip().lower()
