# SPDX-License-Identifier: GPL-3.0-or-later
"""Módulo system."""

from datetime import datetime

from hamstation.core.eventos import Natureza
from hamstation.modules.system import SystemModule
from hamstation.modules.system.modulo import medir_internet


async def _sem_internet():
    return None


async def test_coleta_relogios_e_recursos(contexto):
    modulo = SystemModule(verificar_internet=_sem_internet)
    mensagem = await modulo.coletar(contexto)

    assert mensagem.topico == "system.status"
    assert mensagem.natureza is Natureza.MEDIDO
    dados = mensagem.dados
    utc = datetime.fromisoformat(dados["horario_utc"])
    local = datetime.fromisoformat(dados["horario_local"])
    assert utc == local
    assert local.utcoffset().total_seconds() == -3 * 3600  # America/Sao_Paulo
    assert 0 <= dados["cpu_percent"] <= 100
    assert 0 < dados["memoria_percent"] <= 100
    assert dados["internet"] == {"online": False, "latencia_ms": None}


async def test_internet_so_e_testada_no_intervalo(contexto):
    chamadas = 0

    async def contar():
        nonlocal chamadas
        chamadas += 1
        return 10.0

    modulo = SystemModule(verificar_internet=contar, intervalo_internet=60)
    for _ in range(3):
        mensagem = await modulo.coletar(contexto)
    assert chamadas == 1
    assert mensagem.dados["internet"] == {"online": True, "latencia_ms": 10.0}


async def test_medir_internet_sem_alvo_acessivel():
    # Porta 9 em 127.0.0.1 normalmente recusa a conexão: deve dar None, sem exceção.
    assert await medir_internet((("127.0.0.1", 9),), limite=0.5) is None
