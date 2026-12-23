# SPDX-License-Identifier: GPL-3.0-or-later
"""DX Monitor (Fase 4, entrega 4a): leitura dos spots, telnet e módulo."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hamstation.core.config import StationConfig, salvar_estacao
from hamstation.core.fontes import EstadoFonte
from hamstation.main import create_app
from hamstation.modules.dx import DxModule
from hamstation.modules.dx.arquivo import ArquivoSpots
from hamstation.modules.dx.cluster import DO, DONT, IAC, WILL, WONT, ConexaoCluster
from hamstation.modules.dx.spots import faixa_de, ler_spot, modo_de

AGORA = datetime(2026, 12, 17, 17, 40, 30, tzinfo=UTC)


# --- Leitura das linhas -----------------------------------------------------


def test_le_spot_classico():
    s = ler_spot("DX de PY1XX:     14025.0  K1ABC        CW 599 tnx QSO          1734Z", AGORA)
    assert s is not None
    assert (s.spotter, s.khz, s.indicativo) == ("PY1XX", 14025.0, "K1ABC")
    assert s.comentario == "CW 599 tnx QSO"
    assert s.hora == datetime(2026, 12, 17, 17, 34, tzinfo=UTC)
    assert (s.faixa, s.modo, s.modo_estimado) == ("20m", "CW", False)
    assert s.locator_spotter is None


def test_le_spot_de_skimmer_com_locator():
    linha = "DX de W3LPL-#:   28074.0  PY2ABC       FT8 -12 dB                     1740Z FM19"
    s = ler_spot(linha, AGORA)
    assert s is not None
    assert s.spotter == "W3LPL"
    assert s.locator_spotter == "FM19"
    assert (s.faixa, s.modo) == ("10m", "FT8")


def test_spot_perto_da_meia_noite_e_do_dia_anterior():
    pouco_depois = datetime(2026, 12, 18, 0, 1, tzinfo=UTC)
    s = ler_spot(
        "DX de EA5XX:      7010.0  JA1ABC                                   2359Z", pouco_depois
    )
    assert s is not None
    assert s.hora == datetime(2026, 12, 17, 23, 59, tzinfo=UTC)
    assert s.comentario == ""


@pytest.mark.parametrize(
    "linha",
    [
        "",
        "Hello PY2TESTE, this is VE7CC-1 in Vancouver",
        "WWV de VE7CC <18>:   SFI=148, A=8, K=2, No Storms -> No Storms",
        "DX de PY1XX:  abc  K1ABC  2359Z",
        "DX de PY1XX:     14025.0  K1ABC   CW   2899Z",
    ],
)
def test_linhas_que_nao_sao_spot(linha):
    assert ler_spot(linha, AGORA) is None


def test_corta_comentario_longo_e_remove_controles():
    linha = "DX de PY1XX:  14200.0  K1ABC  \x07" + "x" * 200 + " 1734Z"
    s = ler_spot(linha, AGORA)
    assert s is not None
    assert len(s.comentario) == 60
    assert "\x07" not in s.comentario


@pytest.mark.parametrize(
    ("khz", "comentario", "faixa", "modo", "estimado"),
    [
        (14074.0, "", "20m", "FT8", True),
        (7047.5, "", "40m", "FT4", True),
        (14250.0, "", "20m", "SSB", True),
        (14010.0, "", "20m", "CW", True),
        (10120.0, "", "30m", "CW", True),
        (14085.0, "RTTY contest", "20m", "RTTY", False),
        (3790.0, "lsb up 5", "80m", "SSB", False),
        (144300.0, "", "2m", "SSB", True),
        (6000.0, "", None, None, True),
    ],
)
def test_faixa_e_modo(khz, comentario, faixa, modo, estimado):
    assert faixa_de(khz) == faixa
    assert modo_de(khz, comentario, faixa) == (modo, estimado)


# --- Telnet -------------------------------------------------------------------


def test_recusa_todas_as_opcoes_do_telnet():
    conexao = ConexaoCluster("x", 23, "PY2TESTE")
    dados = bytes([IAC, DO, 1]) + b"login: " + bytes([IAC, WILL, 3])
    texto, respostas = conexao._filtrar_telnet(dados)
    assert texto == b"login: "
    assert respostas == bytes([IAC, WONT, 1, IAC, DONT, 3])


# --- Cluster falso --------------------------------------------------------------

SPOTS = [
    "DX de PY1XX:     14025.0  K1ABC        CW 599                        1734Z",
    "DX de W3LPL-#:   28074.0  PY2ABC       FT8 -12 dB                    1740Z FM19",
    "To ALL de VE7CC: bom dia",
]


class ClusterFalso:
    def __init__(self, enviar_login: bool = True):
        self.enviar_login = enviar_login
        self.logins: list[str] = []
        self.conexoes = 0
        self.servidor: asyncio.Server | None = None

    async def atender(self, leitor, escritor):
        self.conexoes += 1
        try:
            await self._conversar(leitor, escritor)
        except ConnectionError:
            pass  # o cliente pode fechar antes; não importa ao teste
        finally:
            escritor.close()

    async def _conversar(self, leitor, escritor):
        escritor.write(bytes([IAC, DO, 1]) + b"Bem-vindo ao cluster de teste\r\n")
        if self.enviar_login:
            escritor.write(b"login: ")
        await escritor.drain()
        linha = await leitor.readline()
        self.logins.append(linha.replace(bytes([IAC, WONT, 1]), b"").decode().strip())
        for s in SPOTS:
            escritor.write(s.encode() + b"\r\n")
        await escritor.drain()
        await asyncio.sleep(0.05)

    async def __aenter__(self):
        self.servidor = await asyncio.start_server(self.atender, "127.0.0.1", 0)
        self.porta = self.servidor.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *_):
        self.servidor.close()
        await self.servidor.wait_closed()


async def _esperar(condicao, limite=5.0):
    for _ in range(int(limite / 0.02)):
        if condicao():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("tempo esgotado")


@pytest.mark.parametrize("enviar_login", [True, False])
async def test_modulo_entra_le_grava_e_reconecta(contexto, monkeypatch, enviar_login):
    from hamstation.modules.dx import cluster

    monkeypatch.setattr(cluster, "ESPERA_LOGIN_S", 0.2)
    assinatura = contexto.barramento.assinar(["dx.*"])
    arquivo = ArquivoSpots(contexto.sessoes)
    async with ClusterFalso(enviar_login) as falso:
        modulo = DxModule(
            "127.0.0.1",
            falso.porta,
            espera_inicial=0.05,
            passo_gravacao=0.05,
            relogio=lambda: AGORA,
        )
        tarefa = asyncio.create_task(modulo.executar(contexto))
        try:
            await _esperar(lambda: falso.conexoes >= 2 and len(arquivo.recentes()) == 2)
        finally:
            tarefa.cancel()
            with pytest.raises(asyncio.CancelledError):
                await tarefa

    assert falso.logins[0] == "PY2TESTE"
    # O mesmo spot recebido de novo após reconectar não se repete no banco.
    spots = arquivo.recentes()
    assert sorted(s.indicativo for s in spots) == ["K1ABC", "PY2ABC"]
    assert all(s.origem == "DX Cluster 127.0.0.1" for s in spots)

    mensagens = []
    while not assinatura.fila.empty():
        mensagens.append(assinatura.fila.get_nowait())
    topicos = [m.topico for m in mensagens]
    assert "dx.spot" in topicos
    conectados = [m.dados["conectado"] for m in mensagens if m.topico == "dx.estado"]
    assert True in conectados and False in conectados
    spot = next(m for m in mensagens if m.topico == "dx.spot")
    assert spot.fonte == "DX Cluster 127.0.0.1"
    assert spot.dados["indicativo"] == "K1ABC"

    fonte = next(f for f in contexto.fontes.listar() if f.id == "dx.cluster")
    assert fonte.endereco == f"telnet://127.0.0.1:{falso.porta}"
    assert fonte.estado in (EstadoFonte.OK, EstadoFonte.ERRO)
    assert fonte.ultima_atualizacao is not None


async def test_cluster_fora_do_ar_marca_erro_e_tenta_de_novo(contexto):
    async with ClusterFalso() as falso:
        porta = falso.porta
    # Servidor fechado: ninguém atende nessa porta.
    modulo = DxModule("127.0.0.1", porta, espera_inicial=0.05)
    tarefa = asyncio.create_task(modulo.executar(contexto))
    try:
        await _esperar(
            lambda: any(
                f.id == "dx.cluster" and f.falhas_seguidas >= 2 for f in contexto.fontes.listar()
            )
        )
    finally:
        tarefa.cancel()
        with pytest.raises(asyncio.CancelledError):
            await tarefa
    assert modulo.estado["conectado"] is False
    assert "não conectou" in modulo.estado["erro"]


# --- API --------------------------------------------------------------------------


def test_api_lista_spots_mais_novos_primeiro(settings):
    with TestClient(create_app(settings)) as cliente:
        arquivo: ArquivoSpots = cliente.app.state.spots
        for linha in SPOTS:
            spot = ler_spot(linha, AGORA)
            if spot:
                arquivo.gravar([(spot, "DX Cluster teste")])
        resposta = cliente.get("/api/v1/dx/spots?limite=10")
        assert resposta.status_code == 200
        dados = resposta.json()
        assert [d["indicativo"] for d in dados] == ["PY2ABC", "K1ABC"]
        assert dados[0]["modo"] == "FT8"
        assert dados[0]["natureza"] == "medido"
        assert cliente.get("/api/v1/dx/spots?faixa=20m").json()[0]["indicativo"] == "K1ABC"
        assert cliente.get("/api/v1/dx/spots?limite=0").status_code == 422


# --- País e continente (4b) ---------------------------------------------------------

CTY = Path(__file__).parent / "dados" / "cty" / "cty.dat"


async def test_spots_ganham_pais_e_continente_pelo_cty(contexto):
    import httpx2

    consultas = []

    def servidor_cty(pedido):
        consultas.append(pedido)
        return httpx2.Response(200, text=CTY.read_text(encoding="utf-8"))

    assinatura = contexto.barramento.assinar(["dx.*"])
    async with ClusterFalso() as falso:
        modulo = DxModule(
            "127.0.0.1",
            falso.porta,
            espera_inicial=0.05,
            passo_gravacao=0.05,
            relogio=lambda: AGORA,
            url_cty="https://cty.test/cty/cty.dat",
            transporte=httpx2.MockTransport(servidor_cty),
        )
        tarefa = asyncio.create_task(modulo.executar(contexto))
        arquivo = ArquivoSpots(contexto.sessoes)
        try:
            await _esperar(lambda: modulo.paises is not None and falso.conexoes >= 3)
        finally:
            tarefa.cancel()
            with pytest.raises(asyncio.CancelledError):
                await tarefa

    assert len(consultas) == 1
    assert modulo.estado["paises"] == 12
    assert modulo.estado["versao_cty"] == "20261210"
    spots = {s.indicativo: s for s in arquivo.recentes()}
    # O cluster falso só começa a mandar spots depois do login; o cty.dat já
    # pode ou não ter chegado. O que chegou depois dele vem classificado.
    mensagens = []
    while not assinatura.fila.empty():
        mensagens.append(assinatura.fila.get_nowait())
    classificados = [m.dados for m in mensagens if m.topico == "dx.spot" and m.dados["pais"]]
    # Cada reconexão do cluster falso reenvia os spots; depois do cty, vêm classificados.
    # O PY2ABC foi ouvido por um skimmer da América do Norte e a estação (PY2TESTE) é
    # da América do Sul: descartado para não inundar a tela.
    assert {d["indicativo"] for d in classificados} == {"K1ABC"}
    assert modulo.descartados_skimmer > 0
    for dados in classificados:
        if dados["indicativo"] == "K1ABC":
            assert (dados["pais"], dados["continente"], dados["zona_cq"]) == (
                "United States",
                "NA",
                5,
            )
            assert dados["continente_spotter"] == "SA"
        if dados["indicativo"] == "PY2ABC":
            assert (dados["pais"], dados["continente"]) == ("Brazil", "SA")
            assert dados["continente_spotter"] == "NA"
    assert set(spots) == {"K1ABC"}
    # O cluster espera o cty.dat na partida: até os primeiros spots têm país.
    assert spots["K1ABC"].pais == "United States"
    assert spots["K1ABC"].continente_spotter == "SA"
    fonte = next(f for f in contexto.fontes.listar() if f.id == "dx.cty")
    assert fonte.estado == EstadoFonte.OK


async def test_classificar_sem_cty_deixa_vazio():
    modulo = DxModule("x", 23)
    spot = ler_spot(SPOTS[0], AGORA)
    assert modulo.classificar(spot).pais is None
    from hamstation.modules.dx.paises import Paises

    modulo.paises = Paises.ler(CTY.read_text(encoding="utf-8"))
    classificado = modulo.classificar(spot)
    assert (classificado.pais, classificado.continente_spotter) == ("United States", "SA")


# --- Skimmers e RBN (4c) --------------------------------------------------------------


def test_le_sinal_e_velocidade_do_skimmer():
    s = ler_spot("DX de EA5WU-2-#:  14025.0  K1ABC   CW    12 dB  25 WPM  CQ      1734Z", AGORA)
    assert s is not None
    assert (s.spotter, s.skimmer, s.snr_db, s.wpm) == ("EA5WU", True, 12, 25)
    humano = ler_spot(SPOTS[0], AGORA)
    assert (humano.skimmer, humano.snr_db, humano.wpm) == (False, None, None)


@pytest.mark.parametrize(
    ("linha", "todos", "interessa"),
    [
        # Skimmer da Europa ouvindo outra estação: fora (estação na América do Sul).
        ("DX de DL1XX-#:  14025.0  K1ABC   CW 12 dB 25 WPM CQ  1734Z", False, False),
        # Skimmer da Europa ouvindo VOCÊ: sempre interessa.
        ("DX de DL1XX-#:  14025.0  PY2TESTE/P   CW 12 dB 25 WPM CQ  1734Z", False, True),
        # Skimmer do seu continente: interessa.
        ("DX de LU1XX-#:  14025.0  K1ABC   CW 12 dB 25 WPM CQ  1734Z", False, True),
        # Operador humano de qualquer lugar: interessa.
        ("DX de DL1XX:  14025.0  K1ABC   CW 599  1734Z", False, True),
        # Com a opção de todos os continentes ligada.
        ("DX de DL1XX-#:  14025.0  K1ABC   CW 12 dB 25 WPM CQ  1734Z", True, True),
    ],
)
def test_filtro_de_skimmers(linha, todos, interessa):
    from hamstation.modules.dx.paises import Paises

    modulo = DxModule("x", 23, skimmers_todos_continentes=todos)
    modulo.paises = Paises.ler(CTY.read_text(encoding="utf-8"))
    spot = modulo.classificar(ler_spot(linha, AGORA))
    assert modulo.interessa(spot, "PY2TESTE") is interessa


def test_comandos_apos_o_login_sao_enviados():
    class Cluster(ClusterFalso):
        def __init__(self):
            super().__init__()
            self.recebido = b""

        async def _conversar(self, leitor, escritor):
            escritor.write(b"login: ")
            await escritor.drain()
            self.recebido = await asyncio.wait_for(leitor.read(200), 2)
            while len(self.recebido.split(b"\r\n")) < 4:
                self.recebido += await asyncio.wait_for(leitor.read(200), 2)

    async def rodar():
        from hamstation.modules.dx.cluster import ConexaoCluster

        async with Cluster() as falso:
            conexao = ConexaoCluster("127.0.0.1", falso.porta, "PY2TESTE")
            await conexao.abrir()
            await conexao.entrar()
            for c in ["set/skimmer", "set/ft8"]:
                await conexao.enviar(c)
            await asyncio.sleep(0.2)
            await conexao.fechar()
            return falso.recebido

    recebido = asyncio.run(rodar())
    assert recebido.split(b"\r\n")[:3] == [b"PY2TESTE", b"set/skimmer", b"set/ft8"]


def test_api_quem_me_ouviu_e_atividade(settings):
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    salvar_estacao(settings.data_dir, StationConfig(indicativo="PY2TESTE"))
    with TestClient(create_app(settings)) as cliente:
        arquivo: ArquivoSpots = cliente.app.state.spots
        linhas = [
            "DX de DL1XX-#:  14025.0  PY2TESTE   CW 12 dB 25 WPM CQ  1734Z",
            "DX de K3XX-#:   7025.0  PY2TESTE/P   CW 3 dB 22 WPM CQ  1735Z",
            "DX de LU1XX:  14200.0  PY2TESTEX   59  1736Z",
            SPOTS[0],
        ]
        agora = datetime.now(UTC)
        for linha in linhas:
            arquivo.gravar([(ler_spot(linha, agora), "teste")])
        ouvido = cliente.get("/api/v1/dx/ouvido").json()
        assert [d["spotter"] for d in ouvido] == ["K3XX", "DL1XX"]
        assert ouvido[1]["snr_db"] == 12 and ouvido[1]["skimmer"] is True

        atividade = cliente.get("/api/v1/dx/atividade?horas=2&passo_min=30").json()
        assert atividade["passo_min"] == 30
        assert sum(atividade["faixas"]["20m"]) == 3
        assert sum(atividade["faixas"]["40m"]) == 1
        assert len(atividade["faixas"]["20m"]) == 4
        assert cliente.get("/api/v1/dx/atividade?passo_min=1").status_code == 422
