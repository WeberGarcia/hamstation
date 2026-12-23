# SPDX-License-Identifier: GPL-3.0-or-later
"""APRS (Fase 5, entrega 5f): estações em volta da estação pelo APRS-IS.

``dados/aprs/is.txt`` imita o que o APRS-IS envia depois do login, com
indicativos fictícios (prefixo Q) em volta do Rio de Janeiro.
"""

import asyncio
import contextlib
import dataclasses
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hamstation.core.config import StationConfig
from hamstation.main import create_app
from hamstation.modules.aprs import AprsModule, pacote
from hamstation.modules.aprs.conexao import linha_login
from hamstation.modules.aprs.modulo import distancia_rumo
from hamstation.modules.aprs.preferencias import PreferenciasAprs, salvar

LINHAS = (Path(__file__).parent / "dados" / "aprs" / "is.txt").read_text().splitlines()
T = datetime(2026, 12, 18, 16, 0, tzinfo=UTC)


def _linha(origem: str) -> str:
    return next(x for x in LINHAS if x.startswith(origem + ">"))


def test_posicao_sem_hora_com_altitude_e_igate():
    p = pacote.ler(_linha("Q1AAA-10"))
    assert (p.lat, p.lon) == (-22.905, -43.175)
    assert (p.tabela, p.simbolo, p.tipo) == ("/", "#", "estacao")
    assert p.altitude_m == pytest.approx(179.8)
    assert p.comentario == "PHG5130 Digipeater Q1AAA"
    assert p.via == "internet"


def test_mic_e_com_velocidade_rumo_e_igate():
    p = pacote.ler(_linha("Q2BBB-9"))
    assert (p.lat, p.lon) == (-22.905, -43.175)  # 22°54,30'S 43°10,50'W
    assert p.rumo == 260 and p.velocidade_kmh == pytest.approx(1.9)
    assert p.comentario == "Rodando pela orla"
    assert p.via == "Q1AAA-10"


def test_posicao_comprimida():
    p = pacote.ler(_linha("Q3CCC-7"))
    assert p.lat == pytest.approx(-22.95, abs=1e-4)
    assert p.lon == pytest.approx(-43.30, abs=1e-4)
    assert p.simbolo == "k" and p.rumo == 88


def test_estacao_meteorologica_com_hora():
    p = pacote.ler(_linha("Q4DDD-13"))
    assert p.simbolo == "_" and p.comentario == "Estacao meteorologica"
    assert p.clima == {
        "temperatura_c": 27.8,
        "umidade_pct": 78,
        "pressao_hpa": 1012.0,
        "vento_kmh": 6.4,
        "rajada_kmh": 16.1,
        "vento_de_graus": 90,
    }


def test_objeto_item_e_objeto_apagado():
    objetos = [pacote.ler(x) for x in LINHAS if ":;" in x or ":)" in x]
    rep, evento, apagado = objetos
    assert (rep.nome, rep.tipo, rep.simbolo, rep.vivo) == ("REP145.21", "objeto", "r", True)
    assert rep.chave == "REP145.21" and rep.origem == "Q1AAA-10"
    assert (evento.nome, evento.tipo) == ("EVENTO", "item")
    assert apagado.vivo is False


def test_o_que_nao_e_posicao_fica_de_fora():
    for origem in ("Q5EEE", "Q6FFF", "Q7GGG"):
        assert pacote.ler(_linha(origem)) is None
    assert pacote.ler("# aprsc 2.1.19") is None
    assert pacote.ler("") is None
    assert pacote.ler("SEMDOISPONTOS") is None
    assert pacote.ler("Q1AAA>APRS:!0000.00N/00000.00E-") is None  # posição nula


def test_ambiguidade_e_terceiros():
    p = pacote.ler("Q1AAA>APRS:!2254.  S/04310.  W-Casa")
    assert p.lat == pytest.approx(-(22 + 54.5 / 60), abs=1e-4)
    interno = pacote.ler("Q9ZZZ>APRS,qAR,X:}Q8YYY>APRS,TCPIP,Q9ZZZ*:!2254.30S/04310.50W-")
    assert interno.origem == "Q8YYY"


def test_formatos_vistos_no_aprs_is_real():
    """Formatos copiados de uma captura real (18/12/2026, Rio), com indicativos fictícios."""
    hotspot = pacote.ler(
        "Q1AAA-D>APCHP0,TCPIP*,qAC,Q1AAA-DS:!2301.37SW04327.94Wi/A=000000"
        "70cm MMDVM Voice (DMR) 433.05000MHz +0.0000MHz, APRS for DMRGateway"
    )
    assert (hotspot.tabela, hotspot.simbolo) == ("W", "i")
    assert hotspot.altitude_m is None  # /A=000000 = não informado
    assert hotspot.comentario.startswith("70cm MMDVM Voice (DMR)")
    sobreposto = pacote.ler("Q2BBB-R>APDG04,TCPIP*,qAC,X:!2253.05SD04317.17W&/A=000000NXDN")
    assert (sobreposto.tabela, sobreposto.simbolo) == ("D", "&")
    wx = pacote.ler(
        "Q3CCC-13>APRS,TCPIP*,qAC,T2BRAZIL:=2300.04S/04326.29W_.../...g...t086r...p...P..."
        "h63b10115WX RECREIO"
    )
    assert wx.clima == {"temperatura_c": 30.0, "umidade_pct": 63, "pressao_hpa": 1011.5}
    assert wx.comentario == "WX RECREIO"
    objeto = pacote.ler(
        "Q4DDD>APRS,TCPIP*,qAC,FIRST:;P-Q4DDD  *181603z2258.34SP04320.21W#PHG3220DAPNET"
    )
    assert (objeto.nome, objeto.tabela, objeto.simbolo) == ("P-Q4DDD", "P", "#")
    item = pacote.ler("Q5EEE>APZDMR,QTH*,TCPIP*,qAU,X:)Q5EEE-DP!2255.60S/04313.67WrRNG0034 ")
    assert (item.nome, item.tipo, item.simbolo) == ("Q5EEE-DP", "item", "r")
    assert item.via == "internet"


def test_login_somente_recepcao():
    assert linha_login("py2teste", -22.896, -43.21, 100) == (
        "user PY2TESTE pass -1 vers HamStationHub 0.1.0 filter r/-22.90/-43.21/100"
    )


def test_distancia_e_rumo():
    km, rumo = distancia_rumo((-22.9, -43.2), (-23.55, -46.63))  # Rio → São Paulo
    assert 355 < km < 365 and 240 < rumo < 260


def test_guarda_a_ultima_posicao_calcula_distancia_e_expira():
    agora = [T]
    m = AprsModule(relogio=lambda: agora[0])
    m.local = (-22.8958, -43.2083)  # GG87jc
    for x in LINHAS:
        m.receber(x)
    assert set(m.estacoes) == {"Q1AAA-10", "Q2BBB-9", "Q3CCC-7", "Q4DDD-13", "REP145.21", "EVENTO"}
    assert m.recebidos == 10  # comentários do servidor não contam
    e = m.estacoes["Q2BBB-9"]
    assert e["distancia_km"] == pytest.approx(3.6, abs=0.3) and e["pacotes"] == 1
    m.receber(_linha("Q2BBB-9"))
    assert m.estacoes["Q2BBB-9"]["pacotes"] == 2
    # Objeto apagado sai da lista.
    m.receber(_linha("Q1AAA-10").split(":")[0] + ":;REP145.21_181600z2257.00S/04313.50Wr")
    assert "REP145.21" not in m.estacoes
    # Depois da janela (60 min), quem não transmitiu sai.
    agora[0] = T + timedelta(minutes=61)
    m.receber(_linha("Q3CCC-7"))
    m.limpar_antigas(agora[0])
    assert set(m.estacoes) == {"Q3CCC-7"}
    resumo = m.resumo()
    assert resumo["estacoes"][0]["chave"] == "Q3CCC-7" and resumo["raio_km"] == 100


def test_fora_do_raio_fica_de_fora(contexto):
    m = AprsModule(relogio=lambda: T)
    m.local = (-22.8958, -43.2083)
    assert m.receber("Q9ZZZ>APRS,TCPIP*,qAC,X:!2225.12S/04151.84W-") is None  # 148 km
    assert m.receber(_linha("Q3CCC-7")) is not None  # 11 km
    salvar(contexto.settings.data_dir, PreferenciasAprs(raio_km=5))
    m.reler_preferencias(contexto)
    assert m.estacoes == {}


def test_sem_objetos_quando_desligado(contexto):
    salvar(contexto.settings.data_dir, PreferenciasAprs(objetos=False))
    m = AprsModule(relogio=lambda: T)
    m.reler_preferencias(contexto)
    for x in LINHAS:
        m.receber(x)
    assert all(e["tipo"] == "estacao" for e in m.estacoes.values())


async def test_conecta_somente_recepcao_e_publica(contexto):
    recebido = []

    async def servidor(leitor, escritor):
        escritor.write(LINHAS[0].encode() + b"\r\n")
        await escritor.drain()
        recebido.append((await leitor.readline()).decode())
        for x in LINHAS[1:]:
            escritor.write(x.encode() + b"\r\n")
        await escritor.drain()
        with contextlib.suppress(ConnectionError):
            await leitor.read()
        escritor.close()

    srv = await asyncio.start_server(servidor, "127.0.0.1", 0)
    porta = srv.sockets[0].getsockname()[1]
    ctx = dataclasses.replace(
        contexto, estacao=StationConfig(indicativo="PY2TESTE", grid_locator="GG87jc")
    )
    modulo = AprsModule("127.0.0.1", porta)
    assinatura = ctx.barramento.assinar(["aprs.*"])
    tarefa = asyncio.create_task(modulo.executar(ctx))
    try:
        inicio = asyncio.get_running_loop().time()
        while len(modulo.estacoes) < 6:
            assert asyncio.get_running_loop().time() - inicio < 5, "tempo esgotado"
            await asyncio.sleep(0.02)
        await asyncio.sleep(2.2)
    finally:
        tarefa.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await tarefa
        srv.close()
    assert recebido == [
        "user PY2TESTE pass -1 vers HamStationHub 0.1.0 filter r/-22.90/-43.21/100\r\n"
    ]
    mensagens = []
    while not assinatura.fila.empty():
        mensagens.append(assinatura.fila.get_nowait())
    ultima = [x for x in mensagens if x.topico == "aprs.estacoes"][-1].dados
    assert ultima["conectado"] is True and ultima["servidor"] == "T2BRAZIL"
    assert len(ultima["estacoes"]) == 6
    fonte = next(f for f in ctx.fontes.listar() if f.id == "aprs.is")
    assert fonte.estado == "ok"


async def test_sem_grid_aguarda_sem_conectar(contexto):
    ctx = dataclasses.replace(contexto, estacao=StationConfig(grid_locator=None))
    modulo = AprsModule("127.0.0.1", 9)
    tarefa = asyncio.create_task(modulo.executar(ctx))
    await asyncio.sleep(0.3)
    tarefa.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await tarefa
    fonte = next(f for f in ctx.fontes.listar() if f.id == "aprs.is")
    assert fonte.estado == "aguardando" and modulo.erro is None


def test_api_preferencias(settings, na_estacao):
    with TestClient(create_app(settings, modulos=[]), **na_estacao) as cliente:
        assert cliente.get("/api/v1/aprs/preferencias").json()["raio_km"] == 100
        salvo = cliente.put(
            "/api/v1/aprs/preferencias", json={"raio_km": 50, "janela_min": 30, "objetos": False}
        ).json()
        assert salvo == {"raio_km": 50, "janela_min": 30, "objetos": False}
        assert cliente.put("/api/v1/aprs/preferencias", json={"raio_km": 2}).status_code == 422
