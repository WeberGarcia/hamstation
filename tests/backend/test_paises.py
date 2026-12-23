# SPDX-License-Identifier: GPL-3.0-or-later
"""País, continente e zonas pelo cty.dat (Fase 4, entrega 4b)."""

from pathlib import Path

import pytest

from hamstation.modules.dx.paises import ErroCty, Paises

CTY = Path(__file__).parent / "dados" / "cty" / "cty.dat"


@pytest.fixture(scope="module")
def paises():
    return Paises.ler(CTY.read_text(encoding="utf-8"))


def test_le_o_arquivo_e_a_versao(paises):
    # Sicília (*IT9) só vale para o WAE e fica fora.
    assert len(paises) == 12
    assert paises.versao == "20261210"


@pytest.mark.parametrize(
    ("indicativo", "nome", "continente", "cq", "itu"),
    [
        ("PY2TESTE", "Brazil", "SA", 11, 15),
        ("py2abc", "Brazil", "SA", 11, 15),
        ("PY6XX", "Brazil", "SA", 13, 15),  # exceção de zona CQ no prefixo
        ("PY0FB", "Fernando de Noronha", "SA", 11, 13),  # prefixo mais longo vence
        ("PY0ZFO", "Fernando de Noronha", "SA", 11, 13),  # indicativo exato
        ("W1AW", "United States", "NA", 5, 8),
        ("K6XX", "United States", "NA", 3, 6),
        ("KH6ABC", "Hawaii", "OC", 31, 61),
        ("IT9ABC", "Italy", "EU", 15, 28),
        ("JA1XYZ", "Japan", "AS", 25, 45),
        ("ZS6DN", "South Africa", "AF", 38, 57),
        ("PY2TESTE/P", "Brazil", "SA", 11, 15),
        ("KH6/W1AW", "Hawaii", "OC", 31, 61),
        ("W1AW/KH6", "Hawaii", "OC", 31, 61),
        ("DL/PY2TESTE", "Fed. Rep. of Germany", "EU", 14, 28),
        ("W1AW/6", "United States", "NA", 3, 6),
        ("3Y0J", "Antarctica", "SA", 13, 73),
    ],
)
def test_procura(paises, indicativo, nome, continente, cq, itu):
    e = paises.procurar(indicativo)
    assert e is not None
    assert (e.nome, e.continente, e.zona_cq, e.zona_itu) == (nome, continente, cq, itu)


def test_coordenadas_com_longitude_leste_positiva(paises):
    brasil = paises.procurar("PY2TESTE")
    assert (brasil.lat, brasil.lon) == (-10.0, -53.0)
    assert paises.procurar("DL1ABC").lon == 10.0


@pytest.mark.parametrize(
    "indicativo", ["PY2TESTE/MM", "W1AW/AM", "", "Q1ABC", "<script>", "X" * 30]
)
def test_sem_entidade(paises, indicativo):
    assert paises.procurar(indicativo) is None


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "Brasil: 11: 15:\n PY;",
        "Brazil: 11: 15: XX: -10.00: 53.00: 3.0: PY:\n PY;",
        "Brazil: onze: 15: SA: -10.00: 53.00: 3.0: PY:\n PY;",
    ],
)
def test_arquivo_invalido(texto):
    with pytest.raises(ErroCty):
        Paises.ler(texto)
