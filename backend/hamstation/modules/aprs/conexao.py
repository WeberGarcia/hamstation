# SPDX-License-Identifier: GPL-3.0-or-later
"""Conexão de só leitura com o APRS-IS (porta de filtro do usuário, 14580).

O login usa a senha -1: o servidor aceita a estação como não verificada e
não deixa nada sair dela para a rede. O filtro ``r/lat/lon/km`` pede só o
que acontece no raio escolhido. O servidor manda um comentário (``#``) a
cada 20 segundos mais ou menos, o que serve para saber se a conexão caiu.
"""

from __future__ import annotations

import asyncio
import contextlib

from hamstation import __version__

TAMANHO_MAXIMO_LINHA = 1024
SOFTWARE = "HamStationHub"


class ErroAprs(Exception):
    pass


def linha_login(indicativo: str, lat: float, lon: float, raio_km: int) -> str:
    versao = __version__.split(".dev")[0]
    return (
        f"user {indicativo.upper()} pass -1 vers {SOFTWARE} {versao}"
        f" filter r/{lat:.2f}/{lon:.2f}/{raio_km}"
    )


class ConexaoAprs:
    def __init__(self, host: str, porta: int, tempo_limite: float = 20.0) -> None:
        self.host = host
        self.porta = porta
        self.tempo_limite = tempo_limite
        self.servidor: str | None = None
        self._leitor: asyncio.StreamReader | None = None
        self._escritor: asyncio.StreamWriter | None = None

    async def abrir(self, login: str) -> None:
        try:
            self._leitor, self._escritor = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.porta, limit=TAMANHO_MAXIMO_LINHA * 4),
                self.tempo_limite,
            )
        except (OSError, TimeoutError) as erro:
            raise ErroAprs(f"não conectou a {self.host}:{self.porta}: {erro}") from erro
        self._escritor.write(login.encode("ascii", "ignore") + b"\r\n")
        await self._escritor.drain()
        # Espera a resposta do login (# logresp ...), deixando passar o cartaz.
        while True:
            linha = await self.ler_linha(self.tempo_limite)
            if linha.startswith("# logresp"):
                partes = linha.split("server")
                self.servidor = partes[-1].strip(" ,") if len(partes) > 1 else None
                return

    async def ler_linha(self, tempo_limite: float) -> str:
        if self._leitor is None:
            raise ErroAprs("conexão fechada")
        try:
            dados = await asyncio.wait_for(self._leitor.readline(), tempo_limite)
        except ValueError as erro:  # linha longa demais
            raise ErroAprs("linha longa demais do servidor") from erro
        if not dados:
            raise ErroAprs("o servidor fechou a conexão")
        return dados[:TAMANHO_MAXIMO_LINHA].decode("utf-8", "replace").rstrip("\r\n")

    async def fechar(self) -> None:
        if self._escritor is not None:
            self._escritor.close()
            with contextlib.suppress(OSError):
                await self._escritor.wait_closed()
            self._escritor = None
            self._leitor = None
