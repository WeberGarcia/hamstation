# SPDX-License-Identifier: GPL-3.0-or-later
"""Entrega 3c: DRAP, condição das bandas (N0NBH), grid locator e alertas solares."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx2
import pytest

from hamstation.core.geo import locator_para_coordenadas
from hamstation.core.http import ClienteHTTP, ErroFonte
from hamstation.modules.propagacao import PropagacaoModule, hamqsl, noaa
from hamstation.modules.propagacao.alertas import AlertasSolares

DADOS = Path(__file__).parent / "dados"
DRAP = (DADOS / "noaa" / "text" / "drap_global_frequencies.txt").read_text()
XML = (DADOS / "hamqsl" / "solarxml.php").read_text()


# Grid locator -----------------------------------------------------------------


def test_grid_locator_vira_coordenadas():
    assert locator_para_coordenadas("GG87") == (-22.5, -43.0)
    lat, lon = locator_para_coordenadas("gg87jc")  # Rio de Janeiro
    assert -23 < lat < -22.8 and -43.3 < lon < -43.1
    with pytest.raises(ValueError):
        locator_para_coordenadas("ZZ99")


# DRAP ---------------------------------------------------------------------------


def test_drap_global_e_no_local_da_estacao():
    drap = noaa.ler_drap(DRAP, local=locator_para_coordenadas("GG87"))
    assert drap["max_mhz"] == 13.7
    assert drap["local_mhz"] == 11.0
    assert drap["mensagem_raiosx"] == "A M1.4 flare is in progress"
    assert drap["mensagem_protons"] == "Normal Proton Background"
    assert drap["medido_em"] == "2026-12-17T04:05:00+00:00"


def test_drap_sem_grid_nao_inventa_o_local():
    assert noaa.ler_drap(DRAP)["local_mhz"] is None


@pytest.mark.parametrize("texto", ["", "# só cabeçalho", None])
def test_drap_invalido(texto):
    with pytest.raises(ErroFonte):
        noaa.ler_drap(texto)


# Bandas (N0NBH) -----------------------------------------------------------------


def test_bandas_dia_e_noite_e_vhf():
    b = hamqsl.ler_bandas(XML)
    grupos = {g["faixa"]: g for g in b["bandas"]}
    assert list(grupos) == ["80m-40m", "30m-20m", "17m-15m", "12m-10m"]
    assert grupos["80m-40m"] == {"faixa": "80m-40m", "dia": "regular", "noite": "boa"}
    assert grupos["17m-15m"]["dia"] == "boa"
    assert grupos["12m-10m"]["noite"] == "ruim"
    assert all(not v["aberta"] for v in b["vhf"])
    assert b["ruido"] == "S0-S1"
    assert b["medido_em"] == "2026-12-17T03:00:00+00:00"


@pytest.mark.parametrize(
    "texto",
    [
        "<html>fora do ar</html>",
        "<solar><solardata></solardata></solar>",
        '<!DOCTYPE solar [<!ENTITY a "aaaa">]><solar><solardata/></solar>',
        "<solar><solardata>",
    ],
)
def test_bandas_invalidas(texto):
    with pytest.raises(ErroFonte):
        hamqsl.ler_bandas(texto)


# Alertas ------------------------------------------------------------------------

AGORA = datetime(2026, 12, 17, 12, 30, tzinfo=UTC)


def _alertas(contexto):
    return [(a.titulo, a.nivel.value) for a in reversed(contexto.alertas.listar())]


def _iso(minutos_atras):
    return (AGORA - timedelta(minutes=minutos_atras)).isoformat()


def test_tempestade_avisa_uma_vez_e_termina_com_folga(contexto):
    a = AlertasSolares(relogio=lambda: AGORA)
    for kp in (3.0, 5.33, 6.0, 4.33):  # 4,33 ainda conta como a mesma tempestade
        a.avaliar(contexto, "kp", {"kp": kp, "medido_em": _iso(30)})
    assert _alertas(contexto) == [("Tempestade geomagnética (G1)", "atencao")]
    a.avaliar(contexto, "kp", {"kp": 3.67, "medido_em": _iso(30)})
    assert _alertas(contexto)[-1] == ("Tempestade geomagnética terminou", "info")


def test_erupcao_m_e_x(contexto):
    a = AlertasSolares(relogio=lambda: AGORA)
    a.avaliar(contexto, "raiosx", {"classe": "C3.1", "medido_em": _iso(1)})
    a.avaliar(contexto, "raiosx", {"classe": "M1.2", "medido_em": _iso(1)})
    a.avaliar(contexto, "raiosx", {"classe": "X2.0", "medido_em": _iso(1)})
    a.avaliar(contexto, "raiosx", {"classe": "C5.0", "medido_em": _iso(1)})
    assert _alertas(contexto) == [
        ("Erupção solar M1.2", "atencao"),
        ("Erupção solar terminou", "info"),
    ]
    alerta = contexto.alertas.listar()[-1]
    assert alerta.categoria == "solar"
    assert "apagão" in alerta.mensagem


def test_protons(contexto):
    a = AlertasSolares(relogio=lambda: AGORA)
    a.avaliar(contexto, "escalas", {"atual": {"R": 0, "S": 1, "G": 0}, "medido_em": _iso(10)})
    assert _alertas(contexto) == [("Evento de prótons (S1)", "atencao")]


def test_medicao_antiga_nao_dispara(contexto):
    a = AlertasSolares(relogio=lambda: AGORA)
    a.avaliar(contexto, "kp", {"kp": 7.0, "medido_em": _iso(60 * 24)})
    a.avaliar(contexto, "raiosx", {"classe": "X1.0", "medido_em": _iso(120)})
    a.avaliar(contexto, "raiosx", {"classe": "X1.0", "medido_em": None})
    assert _alertas(contexto) == []


# Módulo -------------------------------------------------------------------------


async def test_modulo_com_grid_mostra_drap_no_local_e_bandas(contexto, servidor):
    contexto.estacao = contexto.estacao.model_copy(update={"grid_locator": "GG87"})
    modulo = PropagacaoModule(
        url_base="https://exemplo.test",
        url_hamqsl="https://hamqsl.test",
        transporte=httpx2.MockTransport(servidor),
    )
    modulo.registrar_fontes(contexto)
    cliente = ClienteHTTP(contexto.settings.data_dir / "cache", transporte=modulo.transporte)
    await modulo.ciclo(contexto, cliente)
    assert modulo.indicadores["drap"]["local_mhz"] == 11.0
    assert modulo.indicadores["bandas"]["fonte"] == "N0NBH (hamqsl.com)"
    fonte = next(f for f in contexto.fontes.listar() if f.id == "propagacao.bandas")
    assert fonte.estado == "ok"
    assert fonte.endereco == "https://hamqsl.test/solarxml.php"
    await cliente.fechar()
