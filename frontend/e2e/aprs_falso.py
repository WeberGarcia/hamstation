# SPDX-License-Identifier: GPL-3.0-or-later
"""Imitação do APRS-IS (porta de filtro) para os testes da interface.

Depois da linha de login, responde ``# logresp`` e envia os pacotes de
tests/backend/dados/aprs/is.txt (indicativos fictícios, em volta do Rio de
Janeiro), repetindo a estação móvel a cada 5 s e um comentário a cada 20 s.

Uso: python aprs_falso.py <porta> <is.txt>
"""

import asyncio
import sys
from pathlib import Path

LINHAS = Path(sys.argv[2]).read_text(encoding="utf-8").splitlines()


async def sessao(leitor: asyncio.StreamReader, escritor: asyncio.StreamWriter) -> None:
    try:
        escritor.write(b"# aprsc 2.1.19 (falso para testes)\r\n")
        await escritor.drain()
        login = (await leitor.readline()).decode(errors="replace").split()
        indicativo = login[1] if len(login) > 1 else "N0CALL"
        escritor.write(f"# logresp {indicativo} unverified, server T2FALSO\r\n".encode())
        for linha in LINHAS:
            if not linha.startswith("#"):
                escritor.write(linha.encode() + b"\r\n")
        await escritor.drain()
        movel = next((x for x in LINHAS if x.startswith("Q2BBB-9>")), None)
        n = 0
        while True:
            await asyncio.sleep(5)
            n += 1
            if movel:
                escritor.write(movel.encode() + b"\r\n")
            if n % 4 == 0:
                escritor.write(b"# aprsc 2.1.19 T2FALSO\r\n")
            await escritor.drain()
    except (ConnectionError, OSError):
        pass
    finally:
        escritor.close()


async def principal() -> None:
    servidor = await asyncio.start_server(sessao, "127.0.0.1", int(sys.argv[1]))
    async with servidor:
        await servidor.serve_forever()


if __name__ == "__main__":
    asyncio.run(principal())
