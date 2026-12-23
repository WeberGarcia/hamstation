# SPDX-License-Identifier: GPL-3.0-or-later
"""Supervisor: isolamento de falhas entre módulos (seção 3.1)."""

import asyncio

import pytest

from hamstation.core.eventos import Mensagem
from hamstation.core.supervisor import EstadoModulo, Supervisor
from hamstation.modules.base import StationModule


class Quebrado(StationModule):
    nome = "quebrado"

    def __init__(self):
        self.tentativas = 0

    async def executar(self, contexto):
        self.tentativas += 1
        raise RuntimeError("fonte externa fora do ar")


class Saudavel(StationModule):
    nome = "saudavel"

    async def executar(self, contexto):
        n = 0
        while True:
            n += 1
            contexto.barramento.publicar(
                Mensagem(topico="saudavel.tick", fonte="t", dados={"n": n})
            )
            await asyncio.sleep(0.01)


async def test_falha_de_um_modulo_nao_afeta_os_outros(contexto):
    quebrado, saudavel = Quebrado(), Saudavel()
    supervisor = Supervisor([quebrado, saudavel], contexto, espera_inicial=0.01)
    supervisor.iniciar()
    await asyncio.sleep(0.2)
    try:
        assert supervisor.estados["quebrado"] is EstadoModulo.FALHA
        assert "fonte externa fora do ar" in supervisor.ultimos_erros["quebrado"]
        assert quebrado.tentativas >= 3, "o supervisor deveria tentar de novo"
        assert supervisor.estados["saudavel"] is EstadoModulo.OK
        assert contexto.barramento.ultimas(["saudavel.tick"])[0].dados["n"] > 5
    finally:
        await supervisor.parar()


async def test_espera_cresce_ate_o_limite(contexto):
    quebrado = Quebrado()
    supervisor = Supervisor([quebrado], contexto, espera_inicial=0.01, espera_maxima=0.04)
    supervisor.iniciar()
    await asyncio.sleep(0.25)
    await supervisor.parar()
    # 0.01 + 0.02 + 0.04 + 0.04 ... => cerca de 7 tentativas em 0,25 s, não dezenas
    assert 3 <= quebrado.tentativas <= 9


async def test_estado_publicado_no_barramento(contexto):
    assinatura = contexto.barramento.assinar(["sistema.modulos"])
    supervisor = Supervisor([Quebrado()], contexto, espera_inicial=0.01)
    supervisor.iniciar()
    await asyncio.sleep(0.05)
    await supervisor.parar()
    estados = [assinatura.fila.get_nowait().dados["modulos"]["quebrado"] for _ in range(2)]
    assert estados == ["ok", "falha"]


async def test_parar_cancela_tudo(contexto):
    supervisor = Supervisor([Saudavel()], contexto)
    supervisor.iniciar()
    await asyncio.sleep(0.02)
    await supervisor.parar()
    assert all(t.done() for t in asyncio.all_tasks() if t.get_name().startswith("modulo:"))


def test_nomes_repetidos_sao_recusados(contexto):
    with pytest.raises(ValueError):
        Supervisor([Saudavel(), Saudavel()], contexto)
