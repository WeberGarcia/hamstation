# SPDX-License-Identifier: GPL-3.0-or-later
"""Redes digitais (Fase 5, entrega 5e): últimos ouvidos da BrandMeister.

``dados/brandmeister/lh.txt`` imita os pacotes Socket.IO do servidor de
últimos ouvidos, com a estrutura real observada em 18/12/2026 e indicativos
fictícios (prefixo Q, que não pertence a nenhum país).
"""

import asyncio
import contextlib
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx2
import pytest
import websockets
from fastapi.testclient import TestClient

from hamstation.main import create_app
from hamstation.modules.redes import RedesModule, brandmeister
from hamstation.modules.redes.preferencias import PreferenciasRedes, salvar

DADOS = Path(__file__).parent / "dados" / "brandmeister"
PACOTES = (DADOS / "lh.txt").read_text(encoding="utf-8").splitlines()
T = datetime.fromtimestamp(1797607460, UTC)


def _dados(i):
    return brandmeister.ler_pacote(PACOTES[i])


def test_le_pacote_socketio():
    d = _dados(2)
    assert d["SourceCall"] == "Q1AAA" and d["Event"] == "Session-Stop"
    assert brandmeister.ler_pacote("2") is None
    assert brandmeister.ler_pacote('42["outro",{}]') is None
    assert brandmeister.ler_pacote('42["mqtt",{"topic":"LH","payload":"x"}]') is None


def test_le_chamada_completa_nome_pelo_talker_alias():
    c = brandmeister.ler_chamada(_dados(2), {724: "Brazil Nacional"})
    assert c.indicativo == "Q1AAA" and c.nome == "Ana - Rio"
    assert c.talkgroup == 724 and c.nome_talkgroup == "Brazil Nacional" and c.grupo
    assert c.duracao_s == 12 and c.perda_pct == 1.0


def test_chamada_de_dados_fica_de_fora():
    assert brandmeister.ler_chamada(_dados(7)) is None


def test_filtro_por_pais_talkgroup_e_indicativo():
    p = PreferenciasRedes()
    assert p.interessa(7240001, 72431, "")  # DMR ID brasileiro
    assert p.interessa(2220003, 724, "Q3CCC")  # estrangeiro no TG 724
    assert not p.interessa(3100002, 3100, "Q2BBB")
    p = PreferenciasRedes(indicativos=["q2bbb"])
    assert p.interessa(3100002, 3100, "Q2BBB")
    with pytest.raises(ValueError):
        PreferenciasRedes(prefixos_id=["BR"])


def _modulo_com_pacotes():
    m = RedesModule(relogio=lambda: T)
    m.nomes_tg = brandmeister.ler_talkgroups(
        json.loads((DADOS / "talkgroup.json").read_text(encoding="utf-8"))
    )
    for linha in PACOTES:
        m.receber(brandmeister.ler_pacote(linha))
    return m


def test_guarda_so_o_que_interessa_e_junta_fins_duplicados():
    m = _modulo_com_pacotes()
    assert m.recebidas == len(PACOTES)
    ouvidos = [c.indicativo for c in m.ouvidos.values()]
    # s1 chegou com dois fins (um sem indicativo): fica um só, completo.
    assert ouvidos == ["Q1AAA", "Q4DDD", "Q5EEE"]
    assert [c.indicativo for c in m.no_ar.values()] == ["Q3CCC"]
    resumo = m.resumo(T)
    assert resumo["ouvidos"][0]["indicativo"] == "Q5EEE"  # mais recente primeiro
    assert resumo["ouvidos"][0]["grupo"] is False  # chamada privada
    assert resumo["atividade"][0] == {
        "talkgroup": 724,
        "nome": "Brazil Nacional",
        "chamadas": 1,
        "segundos": 12,
    }


def test_sessao_sem_fim_some_depois_de_5_minutos():
    m = _modulo_com_pacotes()
    m.limpar_perdidas(datetime.fromtimestamp(1797607460 + 400, UTC))
    assert m.no_ar == {}


def test_trocar_o_filtro_tira_o_que_nao_interessa(contexto):
    m = _modulo_com_pacotes()
    salvar(contexto.settings.data_dir, PreferenciasRedes(prefixos_id=[], talkgroups=[72431]))
    m.reler_preferencias(contexto)
    assert [c.indicativo for c in m.ouvidos.values()] == ["Q4DDD"]
    assert m.no_ar == {}


async def test_conecta_entra_na_sala_responde_ping_e_publica(contexto):
    recebido_do_cliente = []

    async def servidor(ws):
        await ws.send('0{"sid":"x","upgrades":[],"pingInterval":25000,"pingTimeout":20000}')
        recebido_do_cliente.append(await ws.recv())
        await ws.send('40{"sid":"y"}')
        recebido_do_cliente.append(await ws.recv())
        await ws.send("2")
        recebido_do_cliente.append(await ws.recv())
        for linha in PACOTES:
            await ws.send(linha)
        await ws.wait_closed()

    def api(pedido: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, content=(DADOS / "talkgroup.json").read_bytes())

    async with websockets.serve(servidor, "127.0.0.1", 0) as srv:
        porta = srv.sockets[0].getsockname()[1]
        modulo = RedesModule(
            url_lh=f"ws://127.0.0.1:{porta}/lh",
            url_api="https://bm.test",
            transporte=httpx2.MockTransport(api),
        )
        assinatura = contexto.barramento.assinar(["redes.*"])
        tarefa = asyncio.create_task(modulo.executar(contexto))
        try:
            inicio = asyncio.get_running_loop().time()
            while len(modulo.ouvidos) < 3:
                assert asyncio.get_running_loop().time() - inicio < 5, "tempo esgotado"
                await asyncio.sleep(0.02)
            await asyncio.sleep(2.2)
        finally:
            tarefa.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await tarefa
    assert recebido_do_cliente == ["40", '42["join","everything"]', "3"]
    assert modulo.nomes_tg[724] == "Brazil Nacional"
    mensagens = []
    while not assinatura.fila.empty():
        mensagens.append(assinatura.fila.get_nowait())
    ultima = [m for m in mensagens if m.topico == "redes.brandmeister"][-1].dados
    assert ultima["conectado"] is True
    assert {o["indicativo"] for o in ultima["ouvidos"]} == {"Q1AAA", "Q4DDD", "Q5EEE"}
    fonte = next(f for f in contexto.fontes.listar() if f.id == "redes.brandmeister")
    assert fonte.estado == "ok"


async def test_sem_rede_marca_a_fonte_com_erro(contexto):
    modulo = RedesModule(
        url_lh="ws://127.0.0.1:9/lh",
        url_api="https://bm.test",
        transporte=httpx2.MockTransport(lambda p: httpx2.Response(404)),
        espera_inicial=60,
    )
    tarefa = asyncio.create_task(modulo.executar(contexto))
    try:
        inicio = asyncio.get_running_loop().time()
        while not any(
            f.id == "redes.brandmeister" and f.estado == "erro" for f in contexto.fontes.listar()
        ):
            assert asyncio.get_running_loop().time() - inicio < 10, "tempo esgotado"
            await asyncio.sleep(0.05)
    finally:
        tarefa.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await tarefa
    assert modulo.conectado is False


def test_api_preferencias(settings, na_estacao):
    with TestClient(create_app(settings, modulos=[]), **na_estacao) as cliente:
        assert cliente.get("/api/v1/redes/preferencias").json()["talkgroups"] == [724]
        novo = {
            "prefixos_id": ["724"],
            "talkgroups": [724, 7242, 724],
            "indicativos": ["py2teste"],
        }
        salvo = cliente.put("/api/v1/redes/preferencias", json=novo).json()
        assert salvo["talkgroups"] == [724, 7242] and salvo["indicativos"] == ["PY2TESTE"]
        ruim = {**novo, "indicativos": ["não é indicativo"]}
        assert cliente.put("/api/v1/redes/preferencias", json=ruim).status_code == 422
