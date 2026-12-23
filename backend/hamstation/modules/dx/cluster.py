# SPDX-License-Identifier: GPL-3.0-or-later
"""Conexão telnet com um DX Cluster.

O cluster pede o indicativo no login e depois envia linhas de texto. Esta
classe cuida só do protocolo: responde às negociações do telnet recusando
todas as opções, faz o login quando aparece o pedido e entrega as linhas
completas. Reconexão e espera ficam com o módulo.
"""

from __future__ import annotations

import asyncio
import contextlib
import re

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240
PEDIDO_LOGIN = re.compile(rb"(login|call|callsign|indicativo)\s*[:>?]?\s*$", re.IGNORECASE)
#: Sem pedido de login nesse tempo, o indicativo é enviado assim mesmo.
ESPERA_LOGIN_S = 15.0
TAMANHO_MAXIMO_LINHA = 512


class ErroCluster(Exception):
    pass


class ConexaoCluster:
    def __init__(self, host: str, porta: int, indicativo: str, tempo_limite: float = 20.0) -> None:
        self.host = host
        self.porta = porta
        self.indicativo = indicativo
        self.tempo_limite = tempo_limite
        self._leitor: asyncio.StreamReader | None = None
        self._escritor: asyncio.StreamWriter | None = None
        self._buffer = bytearray()
        self.logado = False

    async def abrir(self) -> None:
        try:
            self._leitor, self._escritor = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.porta), self.tempo_limite
            )
        except (OSError, TimeoutError) as erro:
            raise ErroCluster(f"não conectou a {self.host}:{self.porta}: {erro}") from erro

    async def fechar(self) -> None:
        if self._escritor is not None:
            self._escritor.close()
            with contextlib.suppress(OSError):
                await self._escritor.wait_closed()
            self._escritor = None

    async def enviar(self, texto: str) -> None:
        if self._escritor is None:
            raise ErroCluster("conexão fechada")
        self._escritor.write(texto.encode("ascii", "ignore") + b"\r\n")
        await self._escritor.drain()

    def _filtrar_telnet(self, dados: bytes) -> tuple[bytes, bytes]:
        """Separa o texto dos comandos telnet e monta as respostas de recusa."""
        texto = bytearray()
        respostas = bytearray()
        i = 0
        while i < len(dados):
            b = dados[i]
            if b != IAC:
                texto.append(b)
                i += 1
                continue
            if i + 1 >= len(dados):
                break
            comando = dados[i + 1]
            if comando in (DO, DONT, WILL, WONT) and i + 2 < len(dados):
                opcao = dados[i + 2]
                if comando == DO:
                    respostas += bytes([IAC, WONT, opcao])
                elif comando == WILL:
                    respostas += bytes([IAC, DONT, opcao])
                i += 3
            elif comando == SB:
                fim = dados.find(bytes([IAC, SE]), i + 2)
                i = len(dados) if fim < 0 else fim + 2
            elif comando == IAC:
                texto.append(IAC)
                i += 2
            else:
                i += 2
        return bytes(texto), bytes(respostas)

    async def _receber(self, espera: float) -> bool:
        if self._leitor is None or self._escritor is None:
            raise ErroCluster("conexão fechada")
        dados = await asyncio.wait_for(self._leitor.read(4096), espera)
        if not dados:
            raise ErroCluster("o cluster fechou a conexão")
        texto, respostas = self._filtrar_telnet(dados)
        if respostas:
            self._escritor.write(respostas)
            await self._escritor.drain()
        self._buffer += texto
        return True

    async def entrar(self) -> None:
        """Espera o pedido de login (ou o tempo limite) e envia o indicativo."""
        loop = asyncio.get_running_loop()
        limite = loop.time() + ESPERA_LOGIN_S
        while not PEDIDO_LOGIN.search(self._buffer.rstrip(b"\r\n")[-60:]):
            restante = limite - loop.time()
            if restante <= 0:
                break
            try:
                await self._receber(restante)
            except TimeoutError:
                break
        self._buffer.clear()
        await self.enviar(self.indicativo)
        self.logado = True

    async def ler_linha(self, espera: float) -> str:
        """Próxima linha recebida; TimeoutError se nada chegar em `espera` s."""
        loop = asyncio.get_running_loop()
        limite = loop.time() + espera
        while b"\n" not in self._buffer:
            if len(self._buffer) > TAMANHO_MAXIMO_LINHA * 4:
                self._buffer.clear()
            restante = limite - loop.time()
            if restante <= 0:
                raise TimeoutError
            await self._receber(restante)
        linha, _, resto = self._buffer.partition(b"\n")
        self._buffer = bytearray(resto)
        return linha[:TAMANHO_MAXIMO_LINHA].decode("latin-1").rstrip("\r")
