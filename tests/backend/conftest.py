# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import httpx2
import pytest

from hamstation.core.config import Settings


@pytest.fixture
def settings(tmp_path, monkeypatch):
    """Settings isolado: ignora o .env real e as variáveis HAMSTATION_ do ambiente."""
    import os

    for nome in list(os.environ):
        if nome.startswith("HAMSTATION_"):
            monkeypatch.delenv(nome)
    return Settings(_env_file=None, data_dir=tmp_path / "data", log_dir=tmp_path / "logs")


@pytest.fixture(autouse=True)
def host_do_testclient(monkeypatch):
    """O TestClient manda ``Host: testserver``; nos testes ele conta como o nome da máquina."""
    from hamstation.core import rede

    monkeypatch.setattr(rede, "nomes_desta_maquina", lambda: {"testserver"})


@pytest.fixture
def na_estacao():
    """Argumentos do TestClient para o navegador da tela da própria estação (ADR 0006)."""
    return {"client": ("127.0.0.1", 50000), "headers": {"X-Estacao": "1"}}


async def _internet_ok() -> float:
    return 12.5


@pytest.fixture(autouse=True)
def sem_internet_real(monkeypatch):
    """Nos testes, o módulo system não acessa a internet de verdade."""
    from hamstation import main
    from hamstation.modules.system import SystemModule

    monkeypatch.setattr(
        main, "modulos_padrao", lambda _settings: [SystemModule(verificar_internet=_internet_ok)]
    )


def criar_contexto(settings):
    """Contexto completo para testar módulos, com banco SQLite temporário."""
    from hamstation.core.alertas import MotorAlertas
    from hamstation.core.config import StationConfig
    from hamstation.core.db import criar_engine, criar_sessoes, migrar
    from hamstation.core.eventos import Barramento
    from hamstation.core.fontes import RegistroFontes
    from hamstation.core.historico import Historico
    from hamstation.modules.base import Contexto

    barramento = Barramento()
    engine = criar_engine(settings.data_dir)
    migrar(engine)
    # Estação de teste (dados fictícios); uma instalação nova começa vazia (R13).
    estacao = StationConfig(indicativo="PY2TESTE", operador="Operador de Teste", cidade="Rio")
    sessoes = criar_sessoes(engine)
    return Contexto(
        barramento=barramento,
        settings=settings,
        estacao=estacao,
        fontes=RegistroFontes(barramento),
        alertas=MotorAlertas(barramento, sessoes, settings.data_dir, estacao.fuso_horario),
        historico=Historico(sessoes),
        sessoes=sessoes,
    )


@pytest.fixture
def contexto(settings):
    return criar_contexto(settings)


DADOS = Path(__file__).parent / "dados"
#: Cada servidor falso lê da sua pasta: exemplo.test imita o NOAA e hamqsl.test o N0NBH.
PASTAS = {"exemplo.test": DADOS / "noaa", "hamqsl.test": DADOS / "hamqsl"}


class ServidorFalso:
    """Imita o NOAA: conta as consultas e pode sair do ar."""

    def __init__(self):
        self.consultas = []
        self.fora_do_ar = False

    def __call__(self, pedido: httpx2.Request) -> httpx2.Response:
        self.consultas.append(pedido)
        if self.fora_do_ar:
            raise httpx2.ConnectError("sem rede", request=pedido)
        arquivo = PASTAS.get(pedido.url.host, DADOS / "noaa") / pedido.url.path.lstrip("/")
        if not arquivo.is_file():
            return httpx2.Response(404)
        if pedido.headers.get("If-None-Match") == '"v1"':
            return httpx2.Response(304)
        return httpx2.Response(200, content=arquivo.read_bytes(), headers={"ETag": '"v1"'})


@pytest.fixture
def servidor():
    """Imitação do servidor do NOAA SWPC com os arquivos de exemplo."""
    return ServidorFalso()
