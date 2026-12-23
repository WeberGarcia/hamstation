# SPDX-License-Identifier: GPL-3.0-or-later
"""Imitação do Open-Meteo, dos avisos do INMET e do CelesTrak para os testes da interface.

Responde a /v1/forecast com a resposta real guardada em
tests/backend/dados/openmeteo/previsao.json, adiantada em dias inteiros até
hoje (para as horas e os dias continuarem alinhados) e com o horário das
condições atuais no quarto de hora corrente.

/avisos/ativos devolve a resposta real do INMET guardada em
tests/backend/dados/inmet/ativos.json (de 17/12/2026), com as datas
adiantadas em dias inteiros para "hoje" continuar sendo hoje em Brasília.

/NORAD/elements/gp.php devolve os elementos orbitais reais guardados em
tests/backend/dados/celestrak/amateur.csv (5 satélites, 18/12/2026) e
/api/transmitters/ os transmissores desses satélites no SatNOGS DB
(tests/backend/dados/satnogs/transmitters.json, CC BY-SA 4.0).

Uso: python openmeteo_falso.py <porta> <previsao.json> <ativos.json>
"""

import json
import re
import sys
import time
from datetime import UTC, date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIA = 86_400


def adiantar(dados: dict) -> dict:
    agora = time.time()
    dias = max(0, int((agora - dados["current"]["time"]) // DIA))
    delta = dias * DIA
    dados["current"]["time"] = int(agora // 900 * 900)
    dados["hourly"]["time"] = [t + delta for t in dados["hourly"]["time"]]
    for campo in ("time", "sunrise", "sunset"):
        dados["daily"][campo] = [t + delta for t in dados["daily"][campo]]
    return dados


#: Dia em que os avisos de exemplo foram obtidos (horário de Brasília).
DIA_AVISOS = date(2026, 12, 17)
DATA = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


def adiantar_avisos(texto: str) -> str:
    hoje = (datetime.now(UTC) - timedelta(hours=3)).date()
    delta = hoje - DIA_AVISOS

    def trocar(m: re.Match) -> str:
        return (date(int(m[1]), int(m[2]), int(m[3])) + delta).isoformat()

    return DATA.sub(trocar, texto)


CIDADES = {
    "results": [
        {
            "name": "Guarapari",
            "latitude": -20.67182,
            "longitude": -40.49762,
            "admin1": "Espírito Santo",
            "country": "Brasil",
            "timezone": "America/Sao_Paulo",
        },
        {
            "name": "Guaraparim",
            "latitude": -21.0,
            "longitude": -41.0,
            "admin1": "Minas Gerais",
            "country": "Brasil",
            "timezone": "America/Sao_Paulo",
        },
    ]
}


class Manipulador(BaseHTTPRequestHandler):
    arquivo: Path
    avisos: Path
    orbitas: Path | None = None
    transmissores: Path | None = None

    def do_GET(self) -> None:
        tipo = "application/json"
        if self.path.startswith("/api/transmitters/") and self.transmissores:
            corpo = self.transmissores.read_bytes()
        elif self.path.startswith("/NORAD/elements/gp.php") and self.orbitas:
            corpo = self.orbitas.read_bytes()
            tipo = "text/csv"
        elif self.path.startswith("/avisos/ativos"):
            corpo = adiantar_avisos(self.avisos.read_text("utf-8")).encode()
        elif self.path.startswith("/v1/search"):
            # Busca de cidade do assistente (Open-Meteo Geocoding): resposta fixa.
            corpo = json.dumps(CIDADES).encode()
        elif self.path.startswith("/v1/forecast"):
            corpo = json.dumps(adiantar(json.loads(self.arquivo.read_text("utf-8")))).encode()
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *args) -> None:
        pass


if __name__ == "__main__":
    porta, arquivo, avisos = int(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    Manipulador.arquivo = arquivo
    Manipulador.avisos = avisos
    # Opcional: elementos orbitais (imita o CelesTrak, grupo "amateur" em CSV).
    Manipulador.orbitas = Path(sys.argv[4]) if len(sys.argv) > 4 else None
    # Opcional: transmissores dos satélites (imita o SatNOGS DB).
    Manipulador.transmissores = Path(sys.argv[5]) if len(sys.argv) > 5 else None
    ThreadingHTTPServer(("127.0.0.1", porta), Manipulador).serve_forever()
