# SPDX-License-Identifier: GPL-3.0-or-later
"""Satélites (Fase 5, entrega 5c): órbitas do CelesTrak e passagens sobre a estação.

``dados/celestrak/amateur.csv`` tem 5 satélites do grupo "amateur" do
CelesTrak (formato OMM em CSV), obtidos em 18/12/2026. Os horários esperados
das passagens sobre GG87jc foram conferidos com a biblioteca Skyfield
(``find_events``), independente do cálculo do HamStation Hub.

``dados/satnogs/transmitters.json`` tem os transmissores desses satélites
(e do FO-29) no SatNOGS DB, obtidos em 18/12/2026 (CC BY-SA 4.0,
Libre Space Foundation e colaboradores).
"""

import asyncio
import contextlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient

from hamstation.main import create_app
from hamstation.modules.satelites import SatelitesModule, orbitas, passagens, transmissores
from hamstation.modules.satelites.modulo import ponto_cardeal
from hamstation.modules.satelites.preferencias import PreferenciasSatelites, salvar

EXEMPLO = Path(__file__).parent / "dados" / "celestrak" / "amateur.csv"
TEXTO = EXEMPLO.read_text(encoding="utf-8")
SATNOGS = Path(__file__).parent / "dados" / "satnogs" / "transmitters.json"
RIO = (-22.8958, -43.2083)  # centro de GG87jc
T0 = datetime(2026, 12, 18, 1, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def sats():
    return {s.norad: s for s in orbitas.ler_csv(TEXTO)}


def test_le_o_csv_omm_inclusive_numero_de_catalogo_de_6_digitos(sats):
    assert set(sats) == {7530, 14129, 25544, 27607, 100465}
    iss = sats[25544]
    assert iss.nome == "ISS (ZARYA)"
    assert 92 < iss.periodo_min < 93
    assert iss.epoca.tzinfo is UTC


def test_csv_sem_colunas_omm_e_recusado():
    with pytest.raises(orbitas.ErroElementos):
        orbitas.ler_csv("NOME,LINHA1\nISS,1 25544U\n")
    with pytest.raises(orbitas.ErroElementos):
        orbitas.ler_csv(TEXTO.splitlines()[0] + "\n")


def test_posicao_da_iss_coerente(sats):
    v = orbitas.Observador(*RIO).visada(sats[25544], T0)
    assert v is not None
    assert 400 < v.altitude_km < 440
    assert -52 < v.latitude < 52
    assert 0 <= v.azimute < 360 and -90 <= v.elevacao <= 90


@pytest.mark.parametrize(
    ("norad", "esperadas"),
    [
        # (horário da elevação máxima em UTC, elevação máxima) segundo o Skyfield
        (25544, [("02:05:49", 15.4), ("03:42:33", 27.2), ("17:04:45", 39.5), ("18:41:36", 11.3)]),
        (27607, [("03:02:06", 5.5), ("04:41:26", 63.5), ("06:21:57", 2.2), ("13:18:15", 7.5)]),
        (100465, [("02:20:00", 19.4), ("12:53:32", 51.5), ("14:28:08", 5.3)]),
    ],
)
def test_passagens_batem_com_o_skyfield(sats, norad, esperadas):
    lista = passagens.calcular(orbitas.Observador(*RIO), sats[norad], T0, 24)
    for (hora, elevacao), p in zip(esperadas, lista, strict=False):
        alvo = datetime.combine(T0.date(), datetime.strptime(hora, "%H:%M:%S").time(), UTC)
        assert abs((p.tca - alvo).total_seconds()) <= 3, (p.tca, hora)
        assert p.elevacao_max == pytest.approx(elevacao, abs=0.2)
        assert p.aos < p.tca < p.los


def test_elevacao_minima_filtra_passagens_baixas(sats):
    obs = orbitas.Observador(*RIO)
    todas = passagens.calcular(obs, sats[27607], T0, 24)
    altas = passagens.calcular(obs, sats[27607], T0, 24, elevacao_minima=10)
    assert len(altas) < len(todas)
    assert all(p.elevacao_max >= 10 for p in altas)


def test_passagem_em_andamento_no_inicio(sats):
    obs = orbitas.Observador(*RIO)
    p = passagens.calcular(obs, sats[27607], T0, 24, elevacao_minima=60)[0]
    meio = p.tca
    em_curso = passagens.calcular(obs, sats[27607], meio, 1)[0]
    assert em_curso.em_andamento
    assert em_curso.aos == pytest.approx(p.aos, abs=timedelta(seconds=2))
    # Começando depois do máximo, o máximo e a direção continuam os reais.
    depois = passagens.calcular(obs, sats[27607], p.tca + timedelta(minutes=2), 1)[0]
    assert depois.em_andamento
    assert depois.elevacao_max == pytest.approx(p.elevacao_max, abs=0.1)
    assert depois.azimute_aos == pytest.approx(p.azimute_aos, abs=0.5)
    assert em_curso.los == pytest.approx(p.los, abs=timedelta(seconds=2))


def test_trajeto_da_passagem_para_o_grafico_polar(sats):
    obs = orbitas.Observador(*RIO)
    p = passagens.calcular(obs, sats[27607], T0, 24, elevacao_minima=60)[0]
    pontos = passagens.trajeto(obs, sats[27607], p.aos, p.los, pontos=30)
    assert len(pontos) == 31
    assert max(x["elevacao"] for x in pontos) == pytest.approx(p.elevacao_max, abs=1)
    assert pontos[0]["elevacao"] < 1 and pontos[-1]["elevacao"] < 1


def test_doppler_e_pontos_cardeais():
    assert orbitas.doppler_hz(145_800_000, -7.0) == pytest.approx(3404, abs=1)
    assert ponto_cardeal(0) == "N" and ponto_cardeal(130) == "SE" and ponto_cardeal(350) == "N"


# --- Frequências (SatNOGS) -------------------------------------------------


def test_transmissores_ativos_por_satelite():
    dados = json.loads(SATNOGS.read_text(encoding="utf-8"))
    tx = transmissores.ler_transmissores(dados)
    so50 = tx[27607]
    assert so50[0]["tipo"] == "repetidora"
    assert so50[0]["subida_min"] == 145_850_000 and so50[0]["descida_min"] == 436_795_000
    assert transmissores.modos(so50) == ["FM"]
    fo29 = tx[24278]
    assert fo29[0]["tipo"] == "transponder" and fo29[0]["modo"] == "USB"
    assert "Digitalker" not in {t["descricao"] for t in fo29}  # inativo
    assert transmissores.modos(fo29) == ["SSB"]
    assert "APRS" in transmissores.modos(tx[25544])
    assert set(transmissores.ler_transmissores(dados, {27607})) == {27607}


def test_transmissores_marca_sem_coordenacao_e_ignora_sem_descida():
    dados = [
        {"norad_cat_id": 1, "status": "active", "downlink_low": 145_800_000, "type": "Transmitter"},
        {"norad_cat_id": 2, "status": "active", "downlink_low": None, "type": "Transmitter"},
        {
            "norad_cat_id": 3,
            "status": "active",
            "downlink_low": 437_000_000,
            "frequency_violation": True,
        },
    ]
    tx = transmissores.ler_transmissores(dados)
    assert set(tx) == {1, 3}
    assert tx[3][0]["sem_coordenacao"] and not tx[1][0]["sem_coordenacao"]
    with pytest.raises(transmissores.ErroTransmissores):
        transmissores.ler_transmissores({"erro": "x"})


# --- Módulo -----------------------------------------------------------------


async def _rodar_ate(modulo, contexto, condicao, limite=10.0):
    tarefa = asyncio.create_task(modulo.executar(contexto))
    try:
        inicio = asyncio.get_running_loop().time()
        while not condicao():
            assert asyncio.get_running_loop().time() - inicio < limite, "tempo esgotado"
            await asyncio.sleep(0.02)
    finally:
        tarefa.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await tarefa


async def test_modulo_publica_passagens_posicoes_e_avisa_favorito(contexto):
    contexto.estacao = contexto.estacao.model_copy(update={"grid_locator": "GG87jc"})
    pedidos = []

    def servidor(pedido: httpx2.Request) -> httpx2.Response:
        pedidos.append(pedido)
        if pedido.url.host == "sn.test":
            return httpx2.Response(200, content=SATNOGS.read_bytes())
        return httpx2.Response(200, content=TEXTO.encode())

    # 5 minutos antes do início da passagem alta do SO-50 (favorito padrão).
    obs = orbitas.Observador(*RIO)
    so50 = orbitas.ler_csv(TEXTO)
    so50 = next(s for s in so50 if s.norad == 27607)
    alta = passagens.calcular(obs, so50, T0, 24, elevacao_minima=60)[0]
    agora = alta.aos - timedelta(minutes=5)

    assinatura = contexto.barramento.assinar(["satelites.*", "alertas.*"])
    modulo = SatelitesModule(
        url_base="https://ct.test",
        url_satnogs="https://sn.test",
        transporte=httpx2.MockTransport(servidor),
        passo=0.01,
        relogio=lambda: agora,
    )
    recebidas = []

    def chegou(topico):
        while not assinatura.fila.empty():
            recebidas.append(assinatura.fila.get_nowait())
        return any(m.topico == topico for m in recebidas)

    await _rodar_ate(
        modulo,
        contexto,
        lambda: (
            chegou("satelites.passagens")
            and chegou("satelites.posicoes")
            and chegou("alertas.novo")
        ),
    )
    assert pedidos[0].url.host == "ct.test"
    assert pedidos[0].url.params["GROUP"] == "amateur"
    assert pedidos[0].url.params["FORMAT"] == "csv"

    resumo = next(m for m in recebidas if m.topico == "satelites.passagens").dados
    assert resumo["fonte"] == "CelesTrak" and "CelesTrak" in resumo["credito"]
    assert resumo["elevacao_minima"] == 10
    assert all(p["elevacao_max"] >= 10 for p in resumo["passagens"])
    assert any(p["norad"] == 27607 and p["favorito"] for p in resumo["passagens"])
    horarios = [p["aos"] for p in resumo["passagens"]]
    assert horarios == sorted(horarios)

    posicoes = next(m for m in recebidas if m.topico == "satelites.posicoes").dados
    assert {s["norad"] for s in posicoes["satelites"]} == {7530, 14129, 25544, 27607, 100465}

    alerta = next(m for m in recebidas if m.topico == "alertas.novo").dados
    assert alerta["categoria"] == "satelites"
    assert alerta["titulo"] == "SAUDISAT 1C (SO-50) passa em 5 min"
    assert "Elevação máxima de 64°" in alerta["mensagem"]
    fonte = next(f for f in contexto.fontes.listar() if f.id == "satelites.celestrak")
    assert fonte.estado == "ok"
    assert modulo.transmissores[27607][0]["tipo"] == "repetidora"
    assert any(p.url.host == "sn.test" for p in pedidos)
    fonte = next(f for f in contexto.fontes.listar() if f.id == "satelites.satnogs")
    assert fonte.estado == "ok"


async def test_aviso_sai_uma_vez_por_passagem(contexto, sats):
    contexto.estacao = contexto.estacao.model_copy(update={"grid_locator": "GG87jc"})
    modulo = SatelitesModule()
    modulo.satelites = sats
    modulo.observador = orbitas.Observador(*RIO)
    modulo.passagens = modulo.calcular_passagens(T0)
    p = next(x for x in modulo.passagens if x.norad == 25544)
    assinatura = contexto.barramento.assinar(["alertas.*"])
    modulo.avisar(contexto, p.aos - timedelta(minutes=9))
    modulo.avisar(contexto, p.aos - timedelta(minutes=8))
    alertas = []
    while not assinatura.fila.empty():
        alertas.append(assinatura.fila.get_nowait())
    novos = [a.dados["titulo"] for a in alertas if a.topico == "alertas.novo"]
    assert novos == ["ISS (ZARYA) passa em 9 min"]


async def test_aviso_desligado_e_nao_favorito_nao_avisam(contexto, sats):
    salvar(contexto.settings.data_dir, PreferenciasSatelites(favoritos=[7530], aviso_minutos=0))
    modulo = SatelitesModule()
    modulo.reler_preferencias(contexto)
    modulo.satelites = sats
    modulo.observador = orbitas.Observador(*RIO)
    modulo.passagens = modulo.calcular_passagens(T0)
    p = next(x for x in modulo.passagens if x.norad == 7530)
    assinatura = contexto.barramento.assinar(["alertas.*"])
    modulo.avisar(contexto, p.aos - timedelta(minutes=5))
    assert assinatura.fila.empty()
    assert modulo.preferencias.favoritos == [7530]


async def test_falha_espera_pelo_menos_15_minutos(contexto):
    contexto.estacao = contexto.estacao.model_copy(update={"grid_locator": "GG87jc"})
    modulo = SatelitesModule(
        url_base="https://ct.test",
        transporte=httpx2.MockTransport(lambda p: httpx2.Response(503)),
        passo=0.01,
    )
    await _rodar_ate(
        modulo,
        contexto,
        lambda: any(
            f.id == "satelites.celestrak" and f.estado != "aguardando"
            for f in contexto.fontes.listar()
        ),
    )
    fonte = next(f for f in contexto.fontes.listar() if f.id == "satelites.celestrak")
    assert fonte.ultimo_erro
    assert modulo._falhas == 1


async def test_sem_grid_nao_consulta(contexto):
    pedidos = []
    modulo = SatelitesModule(
        url_base="https://ct.test",
        transporte=httpx2.MockTransport(lambda p: pedidos.append(p) or httpx2.Response(500)),
        passo=0.01,
    )
    await _rodar_ate(
        modulo,
        contexto,
        lambda: any(f.id == "satelites.celestrak" for f in contexto.fontes.listar()),
    )
    await asyncio.sleep(0.05)
    assert pedidos == []


# --- API --------------------------------------------------------------------


def test_api_preferencias_e_trajeto(settings, sats, na_estacao):
    modulo = SatelitesModule(relogio=lambda: T0)
    modulo.satelites = sats
    modulo.observador = orbitas.Observador(*RIO)
    modulo.usar_transmissores(json.loads(SATNOGS.read_text(encoding="utf-8")))
    app = create_app(settings, modulos=[modulo])
    with TestClient(app, **na_estacao) as cliente:
        padrao = cliente.get("/api/v1/satelites/preferencias").json()
        assert 25544 in padrao["favoritos"] and padrao["elevacao_minima"] == 10
        novo = {"favoritos": [25544, 25544, 27607], "elevacao_minima": 20, "aviso_minutos": 5}
        salvo = cliente.put("/api/v1/satelites/preferencias", json=novo).json()
        assert salvo["favoritos"] == [25544, 27607]
        assert cliente.get("/api/v1/satelites/preferencias").json()["elevacao_minima"] == 20
        assert (
            cliente.put(
                "/api/v1/satelites/preferencias", json={**novo, "elevacao_minima": 90}
            ).status_code
            == 422
        )

        p = passagens.calcular(modulo.observador, sats[27607], T0, 24, elevacao_minima=60)[0]
        r = cliente.get(
            "/api/v1/satelites/27607/trajeto",
            params={"aos": p.aos.isoformat(), "los": p.los.isoformat()},
        )
        assert r.status_code == 200
        assert max(x["elevacao"] for x in r.json()) > 60
        assert (
            cliente.get(
                "/api/v1/satelites/1/trajeto",
                params={"aos": p.aos.isoformat(), "los": p.los.isoformat()},
            ).status_code
            == 404
        )
        assert (
            cliente.get(
                "/api/v1/satelites/27607/trajeto",
                params={"aos": p.los.isoformat(), "los": p.aos.isoformat()},
            ).status_code
            == 422
        )

        tx = cliente.get("/api/v1/satelites/27607/transmissores").json()
        assert tx[0]["descida_min"] == 436_795_000
        assert cliente.get("/api/v1/satelites/1/transmissores").json() == []
        rastro = cliente.get("/api/v1/satelites/25544/rastro", params={"minutos": 10}).json()
        assert len(rastro) == 21
        assert all(-52 < p["latitude"] < 52 for p in rastro)
        assert (
            cliente.get("/api/v1/satelites/25544/rastro", params={"minutos": 999}).status_code
            == 422
        )
