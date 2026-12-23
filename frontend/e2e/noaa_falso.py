# SPDX-License-Identifier: GPL-3.0-or-later
"""Imitação do servidor do NOAA SWPC para os testes da interface.

Serve os arquivos de exemplo de tests/backend/dados/noaa e adianta todos os
horários (múltiplos de 3 h, para o Kp continuar alinhado) até perto de
agora. Assim os gráficos do histórico têm pontos dentro das últimas 24 h
em qualquer dia em que os testes rodarem.

Uso: python noaa_falso.py <porta> <pasta>
"""

import re
import sys
from datetime import UTC, datetime, timedelta
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

#: Horário da medição mais nova nos arquivos de exemplo.
REFERENCIA = datetime(2026, 12, 17, 4, 7, tzinfo=UTC)
TRES_HORAS = timedelta(hours=3)
DATA_HORA = re.compile(rb"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})")


def deslocamento() -> timedelta:
    passos = max(0, (datetime.now(UTC) - REFERENCIA) // TRES_HORAS)
    return passos * TRES_HORAS


def adiantar(conteudo: bytes) -> bytes:
    delta = deslocamento()

    def trocar(m: re.Match) -> bytes:
        original = datetime.fromisoformat(f"{m[1].decode()}T{m[2].decode()}")
        return (original + delta).strftime("%Y-%m-%dT%H:%M:%S").encode()

    return DATA_HORA.sub(trocar, conteudo)


class Manipulador(SimpleHTTPRequestHandler):
    def do_GET(self) -> None:
        caminho = Path(self.translate_path(self.path))
        if not caminho.is_file():
            self.send_error(404)
            return
        corpo = adiantar(caminho.read_bytes())
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *args) -> None:
        pass


if __name__ == "__main__":
    porta, pasta = int(sys.argv[1]), sys.argv[2]
    ThreadingHTTPServer(("127.0.0.1", porta), partial(Manipulador, directory=pasta)).serve_forever()
