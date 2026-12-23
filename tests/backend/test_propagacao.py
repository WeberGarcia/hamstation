# SPDX-License-Identifier: GPL-3.0-or-later
"""Módulo de propagação: leitura do NOAA SWPC, cache e falhas."""

import json
from pathlib import Path

import httpx2
import pytest

from hamstation.core.http import ClienteHTTP, ErroFonte
from hamstation.modules.propagacao import PropagacaoModule, noaa
from hamstation.modules.propagacao.modulo import COLETAS

DADOS = Path(__file__).parent / "dados" / "noaa"
# Os arquivos de exemplo ficam nos mesmos caminhos do servidor do NOAA,
# para servirem também aos testes da interface (Playwright).


def carregar(nome):
    return json.loads((DADOS / nome).read_text())


# Leitores -----------------------------------------------------------------


def test_kp_formato_novo():
    kp = noaa.ler_kp(carregar("products/noaa-planetary-k-index.json"))
    assert kp["kp"] == 2.67
    assert kp["a"] == 12
    assert kp["kp_max_24h"] == 4.67  # últimos 8 períodos de 3 h
    assert kp["medido_em"] == "2026-12-17T00:00:00+00:00"


def test_kp_formato_antigo_com_cabecalho():
    kp = noaa.ler_kp(carregar("noaa-planetary-k-index-antigo.json"))
    assert kp["kp"] == 5.33
    assert kp["medido_em"] == "2026-01-10T03:00:00+00:00"


def test_sfi_escalas_raiosx_vento_e_manchas():
    assert noaa.ler_f107(carregar("products/summary/10cm-flux.json"))["sfi"] == 148
    escalas = noaa.ler_escalas(carregar("products/noaa-scales.json"))
    assert escalas["atual"] == {"R": 0, "S": 0, "G": 0}
    assert escalas["max_24h"] == {"R": 1, "S": 0, "G": 1}
    assert escalas["previsao_amanha"]["r_menor_pct"] == 5
    raiosx = noaa.ler_raiosx(carregar("json/goes/primary/xray-flares-latest.json"))
    assert raiosx["classe"] == "B3.0"
    assert raiosx["ultima_erupcao"]["classe"] == "B3.6"
    vento = noaa.ler_vento(
        carregar("products/summary/solar-wind-mag-field.json"),
        carregar("products/summary/solar-wind-speed.json"),
    )
    assert vento == {
        "bt": 6,
        "bz": -4,
        "velocidade": 512,
        "medido_em": "2026-12-17T04:05:00+00:00",
    }
    assert noaa.ler_manchas(carregar("json/solar-cycle/swpc_observed_ssn.json"))["ssn"] == 118


@pytest.mark.parametrize(
    ("leitor", "dados"),
    [
        (noaa.ler_kp, []),
        (noaa.ler_kp, {"erro": "x"}),
        (noaa.ler_f107, [{"time_tag": "2026-01-01"}]),
        (noaa.ler_escalas, []),
        (noaa.ler_raiosx, [{}]),
        (noaa.ler_manchas, "texto"),
    ],
)
def test_formato_inesperado_vira_erro_de_fonte(leitor, dados):
    with pytest.raises(ErroFonte, match="formato inesperado"):
        leitor(dados)


# Cliente HTTP -------------------------------------------------------------


async def test_cliente_respeita_intervalo_e_usa_etag(tmp_path, servidor):
    cliente = ClienteHTTP(tmp_path, transporte=httpx2.MockTransport(servidor))
    url = "https://exemplo.test/products/summary/10cm-flux.json"
    primeira = await cliente.obter_json(url, intervalo_minimo=60)
    assert primeira.do_cache is False
    segunda = await cliente.obter_json(url, intervalo_minimo=60)
    assert segunda.do_cache is True
    assert len(servidor.consultas) == 1  # dentro do intervalo, nem pergunta

    terceira = await cliente.obter_json(url, intervalo_minimo=0)
    assert servidor.consultas[-1].headers["If-None-Match"] == '"v1"'
    assert terceira.do_cache is True  # 304: aproveitou a cópia
    assert terceira.dados == primeira.dados
    assert "HamStation-Hub" in servidor.consultas[0].headers["User-Agent"]
    await cliente.fechar()


async def test_cliente_sem_rede_levanta_erro_de_fonte(tmp_path, servidor):
    servidor.fora_do_ar = True
    cliente = ClienteHTTP(tmp_path, transporte=httpx2.MockTransport(servidor))
    with pytest.raises(ErroFonte, match=r"sem resposta de exemplo\.test"):
        await cliente.obter_json("https://exemplo.test/x.json")
    await cliente.fechar()


async def test_cliente_erro_http(tmp_path, servidor):
    cliente = ClienteHTTP(tmp_path, transporte=httpx2.MockTransport(servidor))
    with pytest.raises(ErroFonte, match="HTTP 404"):
        await cliente.obter_json("https://exemplo.test/nao-existe.json")
    await cliente.fechar()


# Módulo -------------------------------------------------------------------


def _modulo(servidor):
    return PropagacaoModule(
        url_base="https://exemplo.test",
        url_hamqsl="https://hamqsl.test",
        transporte=httpx2.MockTransport(servidor),
    )


async def test_ciclo_publica_todos_os_indicadores_com_fonte_e_horario(contexto, servidor):
    modulo = _modulo(servidor)
    modulo.registrar_fontes(contexto)
    assinatura = contexto.barramento.assinar(["propagacao.*"])
    cliente = ClienteHTTP(contexto.settings.data_dir / "cache", transporte=modulo.transporte)
    await modulo.ciclo(contexto, cliente)

    mensagem = assinatura.fila.get_nowait()
    indicadores = mensagem.dados["indicadores"]
    assert set(indicadores) == {c.id for c in COLETAS if c.ler}
    for valor in indicadores.values():
        assert valor["fonte"] in ("NOAA SWPC", "N0NBH (hamqsl.com)")
        assert valor["obtido_em"]
        assert valor["medido_em"]
    assert indicadores["sfi"]["sfi"] == 148
    estados = {f.id: f.estado for f in contexto.fontes.listar() if f.modulo == "propagacao"}
    assert set(estados.values()) == {"ok"}
    await cliente.fechar()


async def test_falha_marca_a_fonte_e_espera_cada_vez_mais(contexto, servidor):
    servidor.fora_do_ar = True
    modulo = _modulo(servidor)
    modulo.registrar_fontes(contexto)
    cliente = ClienteHTTP(contexto.settings.data_dir / "cache", transporte=modulo.transporte)
    coleta = COLETAS[0]
    for _ in range(3):
        assert await modulo.atualizar(contexto, cliente, coleta) is False
    fonte = next(f for f in contexto.fontes.listar() if f.id == "propagacao.kp")
    assert fonte.estado == "erro"
    assert fonte.falhas_seguidas == 3
    assert "sem resposta" in fonte.ultimo_erro
    assert modulo._falhas["kp"] == 3
    await cliente.fechar()


async def test_reinicio_sem_internet_mostra_a_ultima_copia(contexto, servidor):
    modulo = _modulo(servidor)
    cliente = ClienteHTTP(contexto.settings.data_dir / "cache", transporte=modulo.transporte)
    modulo.registrar_fontes(contexto)
    await modulo.ciclo(contexto, cliente)
    obtido = modulo.indicadores["kp"]["obtido_em"]
    await cliente.fechar()

    servidor.fora_do_ar = True
    novo = _modulo(servidor)
    cliente2 = ClienteHTTP(contexto.settings.data_dir / "cache", transporte=novo.transporte)
    novo.carregar_cache(cliente2)
    assert novo.indicadores["kp"]["kp"] == 2.67
    assert novo.indicadores["kp"]["obtido_em"] == obtido  # horário original, sem fingir que é novo
    await cliente2.fechar()
