# SPDX-License-Identifier: GPL-3.0-or-later
"""Imitação de um DX Cluster (telnet) para os testes da interface.

Pede o login, envia um lote de spots com o horário de agora e depois um
spot novo a cada poucos segundos. Os indicativos são inventados para teste.

Uso: python cluster_falso.py <porta> [intervalo_s]
"""

import asyncio
import itertools
import sys
from datetime import UTC, datetime

SPOTS = [
    ("PY1XX", 14025.0, "K1ABC", "CW 599 nice signal"),
    ("W3LPL-#", 28074.0, "PY2ABC", "FT8 -12 dB"),
    ("EA5XX", 7074.0, "LU1ABC", ""),
    ("DL1XX", 21295.0, "ZS6ABC", "59 into Europe"),
    ("JA1XX", 18100.0, "VK2ABC", "FT8 -08 dB"),
    ("PY5XX", 3790.0, "CX1ABC", "LSB up 5"),
    ("K3XX-#", 10115.0, "OH1ABC", "CW 22 WPM"),
    ("G4XX", 50313.0, "PP5ABC", "FT8 TEP opening"),
    ("VE3XX", 14085.0, "HK1ABC", "RTTY contest"),
    ("I2XX", 24940.0, "9J2ABC", ""),
    # Skimmers (RBN): dois ouvindo a estação dos testes e um europeu ouvindo
    # outra estação, que o HamStation Hub descarta (estação na América do Sul).
    ("DL1XX-#", 14025.0, "PY2TESTE", "CW 14 dB 24 WPM CQ", "JO62"),
    ("LU1XX-#", 7025.0, "PY2TESTE", "CW 21 dB 24 WPM CQ", "GF05"),
    ("DL2XX-#", 14030.0, "OH1XYZ", "CW 9 dB 28 WPM CQ", "JO31"),
]


def linha(spotter: str, khz: float, indicativo: str, comentario: str, locator: str = "") -> bytes:
    hora = datetime.now(UTC).strftime("%H%MZ")
    texto = f"DX de {spotter + ':':<10}{khz:>9.1f}  {indicativo:<12} {comentario:<30} {hora}"
    if locator:
        texto += f" {locator}"
    return texto.encode() + b"\r\n"


async def atender(leitor, escritor, intervalo: float) -> None:
    try:
        escritor.write(b"Cluster de teste do HamStation Hub\r\nlogin: ")
        await escritor.drain()
        await leitor.readline()
        for s in SPOTS[:6] + SPOTS[-3:]:
            escritor.write(linha(*s))
        await escritor.drain()
        # Nas voltas o spotter muda (PY1X1, PY1X2...): o cluster só informa a
        # hora com minutos, e repetir um spot (inclusive os 6 da entrada) no
        # mesmo minuto faria a estação descartá-lo como duplicado.
        ciclo = SPOTS[6:] + SPOTS[:6]
        for i in itertools.count():
            await asyncio.sleep(intervalo)
            spotter, *resto = ciclo[i % len(ciclo)]
            volta = i // len(ciclo) + 1
            spotter = spotter.replace("XX", f"X{volta % 10}", 1)
            escritor.write(linha(spotter, *resto))
            await escritor.drain()
    except ConnectionError:
        pass
    finally:
        escritor.close()


async def principal(porta: int, intervalo: float) -> None:
    servidor = await asyncio.start_server(lambda r, w: atender(r, w, intervalo), "127.0.0.1", porta)
    async with servidor:
        await servidor.serve_forever()


if __name__ == "__main__":
    asyncio.run(principal(int(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 3.0))
