# SPDX-License-Identifier: GPL-3.0-or-later
"""Histórico de medições: gravação sem duplicar, agrupamento, retenção e API."""

import math
from datetime import UTC, datetime, timedelta

import httpx2
import pytest
from fastapi.testclient import TestClient

from hamstation.core.db import criar_engine, criar_sessoes, migrar
from hamstation.core.historico import Agregacao, Historico, Serie
from hamstation.core.http import ClienteHTTP
from hamstation.main import create_app
from hamstation.modules.propagacao import PropagacaoModule
from hamstation.modules.propagacao.modulo import SERIES

T0 = datetime(2026, 12, 17, 0, 0, tzinfo=UTC)
TODO_PERIODO = (datetime(2000, 1, 1, tzinfo=UTC), datetime(2030, 1, 1, tzinfo=UTC))


def _serie(id_, agregacao=Agregacao.MEDIA, dias=30):
    return Serie(id_, id_, "", "teste", "teste", agregacao, dias)


@pytest.fixture
def sessoes(settings):
    engine = criar_engine(settings.data_dir)
    migrar(engine)
    return criar_sessoes(engine)


def test_gravar_nao_duplica_e_guarda_em_utc(sessoes):
    h = Historico(sessoes)
    h.registrar(_serie("x"))
    pontos = [(T0 + timedelta(minutes=i), float(i)) for i in range(10)]
    assert h.gravar("x", pontos) == 10
    assert h.gravar("x", [*pontos[5:], (T0 + timedelta(minutes=10), 10.0)]) == 1
    assert len(h.consultar("x", *TODO_PERIODO)) == 11
    assert h.ultimo("x") == T0 + timedelta(minutes=10)
    assert h.ultimo("x").tzinfo is UTC


def test_serie_nao_registrada_e_recusada(sessoes):
    with pytest.raises(KeyError):
        Historico(sessoes).gravar("nada", [(T0, 1.0)])


@pytest.mark.parametrize(
    ("agregacao", "esperado"),
    [(Agregacao.MAXIMO, 9.0), (Agregacao.MINIMO, -8.0), (Agregacao.MEDIA, 0.0)],
)
def test_periodo_longo_e_agrupado_sem_perder_picos(sessoes, agregacao, esperado):
    h = Historico(sessoes)
    h.registrar(_serie("x", agregacao))
    # 100 pontos alternando +i e -i: o pico do grupo depende da agregação.
    pontos = [(T0 + timedelta(minutes=i), float(i % 10) * (1 if i % 2 else -1)) for i in range(100)]
    h.gravar("x", pontos)
    agrupado = h.consultar("x", T0, T0 + timedelta(minutes=100), maximo_pontos=10)
    assert len(agrupado) == 10
    valores = [v for _, v in agrupado]
    if agregacao is Agregacao.MAXIMO:
        assert max(valores) == esperado
    elif agregacao is Agregacao.MINIMO:
        assert min(valores) == esperado
    else:
        assert all(abs(v) <= 1 for v in valores)


def test_limpeza_respeita_a_retencao_de_cada_serie(sessoes):
    agora = T0 + timedelta(days=40)
    h = Historico(sessoes, relogio=lambda: agora)
    h.registrar(_serie("rapida", dias=30))
    h.registrar(_serie("lenta", dias=3650))
    for s in ("rapida", "lenta"):
        h.gravar(s, [(T0, 1.0), (agora - timedelta(days=1), 2.0)])
    assert h.limpar() == 1
    assert len(h.consultar("rapida", *TODO_PERIODO)) == 1
    assert len(h.consultar("lenta", *TODO_PERIODO)) == 2


def test_pontos_simulados_nao_aparecem_fora_da_demonstracao(sessoes):
    demo = Historico(sessoes, demo=True)
    normal = Historico(sessoes)
    for h in (demo, normal):
        h.registrar(_serie("x"))
    demo.gravar("x", [(T0, 1.0)])
    assert normal.consultar("x", *TODO_PERIODO) == []
    assert normal.ultimo("x") is None
    assert demo.consultar("x", *TODO_PERIODO) == [(int(T0.timestamp()), 1.0)]


# Módulo de propagação ---------------------------------------------------------


def _modulo(servidor):
    return PropagacaoModule(
        url_base="https://exemplo.test",
        url_hamqsl="https://hamqsl.test",
        transporte=httpx2.MockTransport(servidor),
    )


async def test_ciclo_grava_o_historico_de_todas_as_series(contexto, servidor):
    modulo = _modulo(servidor)
    modulo.registrar_fontes(contexto)
    cliente = ClienteHTTP(contexto.settings.data_dir / "cache", transporte=modulo.transporte)
    await modulo.ciclo(contexto, cliente)

    h = contexto.historico
    serie = {s.id: h.consultar(s.id, *TODO_PERIODO, maximo_pontos=2000) for s in SERIES}
    assert len(serie["kp"]) == 57  # 7 dias a cada 3 horas
    assert serie["kp"][-1][1] == 2.67
    assert len(serie["sfi"]) == 30
    assert len(serie["manchas"]) == 30
    # 6 h minuto a minuto (360) + 1 dia a cada 5 min (289), sem repetir os 73 em comum.
    assert len(serie["raiosx"]) == 576
    assert all(v > 0 for _, v in serie["raiosx"])
    # Só o satélite ativo entra (o arquivo de exemplo traz um inativo com 99 e 9999).
    assert max(v for _, v in serie["bz"]) < 99
    assert serie["velocidade"][-1][1] == 512
    assert max(v for _, v in serie["velocidade"]) < 9999
    assert len(serie["velocidade"]) == 290  # 289 do RTSW + o resumo das 04:04
    # Os arquivos grandes, só de histórico, não são guardados no cartão.
    caminhos = {p.url.path for p in servidor.consultas}
    assert "/json/rtsw/rtsw_mag_1m.json" in caminhos
    assert cliente.ler_cache("https://exemplo.test/json/rtsw/rtsw_mag_1m.json") is None
    assert cliente.ler_cache("https://exemplo.test/products/noaa-planetary-k-index.json")
    # A recuperação do último dia roda uma vez só.
    assert modulo._proxima["vento_1d"] == math.inf
    await cliente.fechar()


async def test_recuperacao_pulada_quando_ja_ha_dado_recente(contexto, servidor):
    modulo = _modulo(servidor)
    modulo.registrar_fontes(contexto)
    agora = datetime.now(UTC)
    for s in ("raiosx", "bt", "bz", "velocidade"):
        contexto.historico.gravar(s, [(agora - timedelta(minutes=5), 1.0)])
    cliente = ClienteHTTP(contexto.settings.data_dir / "cache", transporte=modulo.transporte)
    await modulo.ciclo(contexto, cliente)
    caminhos = {p.url.path for p in servidor.consultas}
    assert "/json/goes/primary/xrays-1-day.json" not in caminhos
    assert "/json/rtsw/rtsw_wind_1m.json" not in caminhos
    assert "/json/goes/primary/xrays-6-hour.json" in caminhos
    await cliente.fechar()


# API --------------------------------------------------------------------------


def test_api_do_historico(settings):
    app = create_app(settings, modulos=[])
    with TestClient(app) as cliente:
        h = app.state.historico
        for s in SERIES:
            h.registrar(s)
        agora = datetime.now(UTC)
        h.gravar("kp", [(agora - timedelta(hours=3 * i), float(i)) for i in range(16)])

        series = cliente.get("/api/v1/historico/series").json()
        assert {s["id"] for s in series} == {s.id for s in SERIES}
        assert next(s for s in series if s["id"] == "raiosx")["logaritmica"] is True

        r = cliente.get("/api/v1/historico", params={"series": "kp,bz", "horas": 24})
        assert r.status_code == 200
        corpo = r.json()
        assert corpo["natureza"] == "medido"
        kp = corpo["series"]["kp"]
        assert kp["fonte"] == "NOAA SWPC"
        assert len(kp["pontos"]) == 8  # só as últimas 24 h
        assert kp["pontos"] == sorted(kp["pontos"])
        assert corpo["series"]["bz"]["pontos"] == []

        assert cliente.get("/api/v1/historico", params={"series": "kp,xyz"}).status_code == 404
        assert (
            cliente.get("/api/v1/historico", params={"series": "kp", "horas": 0}).status_code == 422
        )
