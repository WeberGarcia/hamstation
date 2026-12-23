# SPDX-License-Identifier: GPL-3.0-or-later
"""Meteorologia (Fase 5): previsão do Open-Meteo (5a) e proteção da estação (5b).

O arquivo de exemplo é uma resposta real do Open-Meteo para GG87jc (Rio de
Janeiro), obtida em 18/12/2026 às 00:30 UTC.
"""

import asyncio
import contextlib
import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest

from hamstation.core.http import ErroFonte
from hamstation.modules.clima import ClimaModule, protecao
from hamstation.modules.clima.openmeteo import caminho_previsao, descricao, ler_previsao

EXEMPLO = Path(__file__).parent / "dados" / "openmeteo" / "previsao.json"
DADOS = json.loads(EXEMPLO.read_text(encoding="utf-8"))
#: Hora da consulta do exemplo (o "current" é das 00:30 UTC).
AGORA = datetime(2026, 12, 18, 0, 32, tzinfo=UTC)
FUSO = "America/Sao_Paulo"


def test_caminho_pede_unixtime_fuso_e_sete_dias():
    caminho = caminho_previsao(-22.9479, -43.2083, FUSO)
    partes = urlsplit(caminho)
    assert partes.path == "/v1/forecast"
    q = parse_qs(partes.query)
    assert q["latitude"] == ["-22.9479"] and q["longitude"] == ["-43.2083"]
    assert q["timeformat"] == ["unixtime"] and q["timezone"] == [FUSO]
    assert q["forecast_days"] == ["7"] and q["wind_speed_unit"] == ["kmh"]
    assert "weather_code" in q["current"][0] and "cape" in q["hourly"][0]


def test_le_condicoes_atuais():
    p = ler_previsao(DADOS, AGORA, FUSO)
    a = p["atual"]
    assert a["medido_em"] == "2026-12-18T00:30:00+00:00"
    assert a["temperatura"] == 23.1 and a["sensacao"] == 26.7
    assert a["umidade"] == 87 and a["pressao_hpa"] == 1014.0
    assert a["codigo"] == 3 and a["descricao"] == "Nublado"
    assert a["dia"] is False
    assert a["vento_kmh"] == 4.7 and a["vento_direcao"] == 72 and a["rajada_kmh"] == 13.0
    assert p["fonte"] == "Open-Meteo" and "CC BY 4.0" in p["credito"]


def test_proximas_24_horas_comecam_na_hora_atual():
    horas = ler_previsao(DADOS, AGORA, FUSO)["horas"]
    assert len(horas) == 24
    assert horas[0]["hora"] == "2026-12-18T00:00:00+00:00"
    assert all(h["temperatura"] is not None for h in horas)
    assert {"prob_chuva", "chuva_mm", "codigo", "rajada_kmh", "cape"} <= horas[0].keys()


def test_sete_dias_com_data_local():
    dias = ler_previsao(DADOS, AGORA, FUSO)["dias"]
    assert len(dias) == 7
    assert dias[0]["data"] == "2026-12-17"
    assert dias[0]["descricao"] == "Pancadas de chuva"
    assert dias[0]["maxima"] == 25.0 and dias[0]["minima"] == 22.7
    assert dias[0]["prob_chuva"] == 100
    assert dias[0]["nascer"].startswith("2026-12-17T")


def test_resposta_incompleta_ou_recusada():
    with pytest.raises(ErroFonte, match="sem as condições"):
        ler_previsao({"hourly": {}}, AGORA, FUSO)
    with pytest.raises(ErroFonte, match="recusou"):
        ler_previsao({"error": True, "reason": "Latitude must be in range"}, AGORA, FUSO)
    parcial = ler_previsao({"current": {"time": 1797553800, "weather_code": 95}}, AGORA, FUSO)
    assert parcial["atual"]["temperatura"] is None
    assert parcial["atual"]["descricao"] == "Trovoada"
    assert parcial["horas"] == [] and parcial["dias"] == []


def test_descricao_de_codigo_desconhecido():
    assert descricao(42) == "Código 42"
    assert descricao(None) is None


async def _rodar_ate(modulo, contexto, condicao, limite=5.0):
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


async def test_modulo_publica_a_previsao_e_marca_a_fonte(contexto):
    contexto.estacao = contexto.estacao.model_copy(update={"grid_locator": "GG87jc"})
    pedidos = []

    def servidor(pedido: httpx2.Request) -> httpx2.Response:
        pedidos.append(pedido)
        return httpx2.Response(200, content=EXEMPLO.read_bytes())

    assinatura = contexto.barramento.assinar(["clima.*"])
    modulo = ClimaModule(
        url_base="https://om.test",
        transporte=httpx2.MockTransport(servidor),
        passo=0.01,
        relogio=lambda: AGORA,
    )
    await _rodar_ate(modulo, contexto, lambda: modulo.previsao is not None)
    mensagem = assinatura.fila.get_nowait()
    assert mensagem.topico == "clima.previsao"
    assert mensagem.dados["atual"]["temperatura"] == 23.1
    assert pedidos[0].url.host == "om.test"
    assert pedidos[0].url.params["latitude"] == "-22.8958"
    fonte = next(f for f in contexto.fontes.listar() if f.id == "clima.openmeteo")
    assert fonte.estado == "ok"


async def test_sem_grid_nao_consulta(contexto):
    pedidos = []
    modulo = ClimaModule(
        url_base="https://om.test",
        transporte=httpx2.MockTransport(lambda p: pedidos.append(p) or httpx2.Response(500)),
        passo=0.01,
    )
    await _rodar_ate(
        modulo, contexto, lambda: any(f.id == "clima.openmeteo" for f in contexto.fontes.listar())
    )
    await asyncio.sleep(0.05)
    assert pedidos == []
    fonte = next(f for f in contexto.fontes.listar() if f.id == "clima.openmeteo")
    assert "grid" in fonte.descricao


# --- Proteção da estação (5b) -----------------------------------------------


def _previsao(codigo_atual=3, horas=(), rajada=13.0, obtido="2026-12-18T00:30:00+00:00"):
    return {
        "obtido_em": obtido,
        "atual": {"codigo": codigo_atual, "descricao": "Trovoada", "rajada_kmh": rajada},
        "horas": [
            {
                "hora": f"2026-12-18T{h:02d}:00:00+00:00",
                "codigo": c,
                "cape": cape,
                "prob_chuva": prob,
                "rajada_kmh": r,
            }
            for h, c, cape, prob, r in horas
        ],
    }


def test_protecao_normal_com_o_exemplo_real():
    previsao = ler_previsao(DADOS, AGORA, FUSO)
    risco = protecao.avaliar(previsao, AGORA, FUSO)
    assert risco == {"nivel": "normal", "raios": False, "vento_forte": False, "motivos": []}


def test_trovoada_agora_e_perigo():
    risco = protecao.avaliar(_previsao(codigo_atual=95), AGORA, FUSO)
    assert risco["nivel"] == "perigo" and risco["raios"] is True
    assert "agora" in risco["motivos"][0]


def test_trovoada_prevista_e_instabilidade_sao_atencao():
    prevista = _previsao(horas=[(1, 3, 0, 10, 10), (2, 95, 800, 70, 20)])
    risco = protecao.avaliar(prevista, AGORA, FUSO)
    assert risco["nivel"] == "atencao" and risco["raios"] is True
    assert risco["motivos"] == ["Trovoada prevista a partir das 23h"]
    # Fora da janela de 3 horas: não conta.
    longe = _previsao(horas=[(5, 95, 800, 70, 20)])
    assert protecao.avaliar(longe, AGORA, FUSO)["nivel"] == "normal"
    instavel = _previsao(horas=[(1, 80, 2200, 60, 20)])
    risco = protecao.avaliar(instavel, AGORA, FUSO)
    assert risco["raios"] is True and "CAPE 2200" in risco["motivos"][0]
    # CAPE alto sem chuva provável: não basta.
    seco = _previsao(horas=[(1, 2, 2200, 10, 20)])
    assert protecao.avaliar(seco, AGORA, FUSO)["raios"] is False


def test_rajadas_fortes():
    risco = protecao.avaliar(_previsao(horas=[(2, 3, 0, 0, 72)]), AGORA, FUSO)
    assert risco["nivel"] == "atencao" and risco["vento_forte"] is True
    assert risco["raios"] is False and risco["motivos"] == ["Rajadas de até 72 km/h"]


def test_alertas_de_protecao_avisam_inicio_e_fim(contexto):
    alertas = protecao.AlertasProtecao()
    p = _previsao(codigo_atual=95)
    p["protecao"] = protecao.avaliar(p, AGORA, FUSO)
    alertas.avaliar(contexto, p, AGORA)
    alertas.avaliar(contexto, p, AGORA)  # o mesmo evento não repete
    [alerta] = contexto.alertas.listar()
    assert alerta.categoria == "protecao" and alerta.seguranca is True
    assert alerta.titulo == "Trovoada no local da estação" and alerta.nivel == "perigo"
    assert "Desconecte e aterre as antenas" in alerta.mensagem
    calmo = _previsao()
    calmo["protecao"] = protecao.avaliar(calmo, AGORA, FUSO)
    alertas.avaliar(contexto, calmo, AGORA)
    assert contexto.alertas.listar()[0].titulo == "Risco de raios encerrado"


def test_previsao_velha_nao_alerta(contexto):
    p = _previsao(codigo_atual=95, obtido="2026-12-17T18:00:00+00:00")
    p["protecao"] = protecao.avaliar(p, AGORA, FUSO)
    protecao.AlertasProtecao().avaliar(contexto, p, AGORA)
    assert contexto.alertas.listar() == []
