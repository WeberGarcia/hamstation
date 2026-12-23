# SPDX-License-Identifier: GPL-3.0-or-later
"""Avisos do INMET (Fase 5, entrega 5b).

O arquivo de exemplo é a resposta real de /avisos/ativos de 17/12/2026 às
21:45 (Brasília), lida no computador do operador (o servidor do INMET não
responde fora do Brasil). Para caber no repositório, o ícone foi removido,
as listas de municípios foram cortadas e cada polígono tem no máximo 60
pontos; nada mais foi mudado.
"""

import asyncio
import contextlib
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx2
import pytest

from hamstation.core.http import ErroFonte
from hamstation.modules.clima import ClimaModule
from hamstation.modules.clima.inmet import area_contem, ler_avisos

EXEMPLO = Path(__file__).parent / "dados" / "inmet" / "ativos.json"
DADOS = json.loads(EXEMPLO.read_text(encoding="utf-8"))
RIO = (-22.8958, -43.2083)  # centro de GG87jc
AGORA = datetime(2026, 12, 18, 0, 45, tzinfo=UTC)  # 17/12 21:45 em Brasília


def test_ponto_no_poligono():
    quadrado = {"type": "Polygon", "coordinates": [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]]}
    assert area_contem(quadrado, 5, 5)
    assert not area_contem(quadrado, 15, 5)
    com_buraco = {
        "type": "Polygon",
        "coordinates": [
            [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]],
            [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]],
        ],
    }
    assert not area_contem(com_buraco, 5, 5)
    multi = {"type": "MultiPolygon", "coordinates": [quadrado["coordinates"]]}
    assert area_contem(multi, 1, 1)
    assert not area_contem({"type": "Point", "coordinates": [1, 1]}, 1, 1)
    assert not area_contem(None, 1, 1)


def test_avisos_que_cobrem_o_rio():
    avisos = ler_avisos(DADOS, *RIO, AGORA)
    assert [a["id"] for a in avisos] == [56739, 56729, 56748, 56742]
    perigo = avisos[0]
    assert perigo["evento"] == "Tempestade" and perigo["severidade"] == "Perigo"
    assert perigo["grau"] == 2 and perigo["cor"] == "#F96602"
    assert perigo["em_vigor"] is True
    assert perigo["inicio"] == "2026-12-17T08:50:00-03:00"
    assert perigo["fim"] == "2026-12-17T23:59:00-03:00"
    assert perigo["riscos"][0].startswith("Chuva entre 30 e 60 mm/h")
    assert perigo["link"] == "https://avisos.inmet.gov.br/56739"
    # O de amanhã aparece como previsto.
    assert [a["em_vigor"] for a in avisos[2:]] == [False, False]


def test_avisos_terminados_saem_e_duplicados_aparecem_uma_vez():
    madrugada = datetime(2026, 12, 18, 4, 0, tzinfo=UTC)  # 18/12 01:00 em Brasília
    assert [a["id"] for a in ler_avisos(DADOS, *RIO, madrugada)] == [56748, 56742]
    # A onda de calor na Bahia vem em "hoje" e em "futuro": entra uma vez só.
    irece = (-11.3, -41.85)
    assert [a["id"] for a in ler_avisos(DADOS, *irece, AGORA)].count(56743) == 1


def test_resposta_invalida():
    with pytest.raises(ErroFonte):
        ler_avisos({"mensagem": "fora do ar"}, *RIO, AGORA)
    estragado = {"hoje": [{"id": 1, "fim": "2026-12-17 23:59", "poligono": "{nao é json"}]}
    assert ler_avisos(estragado, *RIO, AGORA) == []


async def test_modulo_publica_avisos_e_alerta_uma_vez(contexto):
    contexto.estacao = contexto.estacao.model_copy(update={"grid_locator": "GG87jc"})
    previsao = Path(__file__).parent / "dados" / "openmeteo" / "previsao.json"

    def servidor(pedido: httpx2.Request) -> httpx2.Response:
        if pedido.url.host == "inmet.test":
            return httpx2.Response(200, content=EXEMPLO.read_bytes())
        return httpx2.Response(200, content=previsao.read_bytes())

    modulo = ClimaModule(
        url_base="https://om.test",
        url_inmet="https://inmet.test",
        transporte=httpx2.MockTransport(servidor),
        relogio=lambda: AGORA,
    )
    tarefa = asyncio.create_task(modulo.executar(contexto))
    try:
        for _ in range(250):
            if modulo.avisos is not None:
                break
            await asyncio.sleep(0.02)
    finally:
        tarefa.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await tarefa
    assert [a["id"] for a in modulo.avisos["avisos"]] == [56739, 56729, 56748, 56742]
    titulos = [a.titulo for a in contexto.alertas.listar() if a.categoria == "clima"]
    assert sorted(titulos) == sorted(
        [
            "INMET: Tempestade (Perigo)",
            "INMET: Tempestade (Perigo Potencial)",
            "INMET: Tempestade (Perigo Potencial)",
            "INMET: Tempestade (Perigo Potencial)",
        ]
    )
    perigo = next(a for a in contexto.alertas.listar() if a.titulo.endswith("(Perigo)"))
    assert perigo.nivel == "atencao"
    assert "em vigor" in perigo.mensagem and "até 17/12 23:59 (Brasília)" in perigo.mensagem
    fonte = next(f for f in contexto.fontes.listar() if f.id == "clima.inmet")
    assert fonte.estado == "ok"
    # Uma nova leitura com os mesmos avisos não repete os alertas.
    modulo._alertar_avisos(contexto, modulo.avisos["avisos"])
    assert len([a for a in contexto.alertas.listar() if a.categoria == "clima"]) == 4
