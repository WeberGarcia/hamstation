# SPDX-License-Identifier: GPL-3.0-or-later
"""Motor de alertas (seção 17)."""

import asyncio
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from hamstation.core.alertas import (
    MotorAlertas,
    Nivel,
    PreferenciasAlertas,
    Silencio,
    carregar_preferencias,
)
from hamstation.core.db import criar_engine, criar_sessoes, migrar
from hamstation.core.eventos import Barramento, Natureza
from hamstation.core.supervisor import Supervisor
from hamstation.main import create_app
from hamstation.modules.base import StationModule
from hamstation.modules.system import SystemModule

# 02:00 em São Paulo (UTC-3) = 05:00 UTC; 15:00 em São Paulo = 18:00 UTC.
MADRUGADA = datetime(2026, 12, 17, 5, 0, tzinfo=UTC)
TARDE = datetime(2026, 12, 17, 18, 0, tzinfo=UTC)


@pytest.fixture
def motor(settings):
    engine = criar_engine(settings.data_dir)
    migrar(engine)
    relogio = {"agora": TARDE}
    m = MotorAlertas(
        Barramento(),
        criar_sessoes(engine),
        settings.data_dir,
        "America/Sao_Paulo",
        relogio=lambda: relogio["agora"],
    )
    m.relogio_teste = relogio
    yield m
    engine.dispose()


def _condicao(motor, ativa, **extra):
    return motor.condicao(
        "teste.x",
        ativa,
        categoria="conectividade",
        nivel=Nivel.ATENCAO,
        titulo="Caiu",
        mensagem="caiu",
        **extra,
    )


def test_condicao_avisa_uma_vez_enquanto_persiste(motor):
    assert _condicao(motor, True) is not None
    for _ in range(5):
        assert _condicao(motor, True) is None
    assert len(motor.listar()) == 1
    # Terminou e voltou: é um evento novo.
    assert _condicao(motor, False) is None
    assert _condicao(motor, True) is not None
    assert len(motor.listar()) == 2


def test_condicao_pode_avisar_quando_volta_ao_normal(motor):
    _condicao(motor, True, titulo_normal="Voltou")
    alerta = _condicao(motor, False, titulo_normal="Voltou")
    assert alerta.titulo == "Voltou"
    assert alerta.nivel is Nivel.INFO


def test_alerta_e_publicado_no_barramento(motor):
    assinatura = motor._barramento.assinar(["alertas.*"])
    alerta = _condicao(motor, True)
    novo = assinatura.fila.get_nowait()
    assert novo.topico == "alertas.novo"
    assert novo.dados["id"] == alerta.id
    assert novo.dados["categoria_nome"] == "Conectividade"
    resumo = assinatura.fila.get_nowait()
    assert resumo.topico == "alertas.resumo"
    assert resumo.dados == {"nao_lidos": 1}


@pytest.mark.parametrize(
    ("inicio", "fim", "hora", "esperado"),
    [
        ("22:00", "07:00", "23:30", True),
        ("22:00", "07:00", "02:00", True),
        ("22:00", "07:00", "07:00", False),
        ("22:00", "07:00", "15:00", False),
        ("13:00", "17:00", "15:00", True),
        ("13:00", "17:00", "17:30", False),
        ("08:00", "08:00", "08:00", False),
    ],
)
def test_janela_de_silencio(inicio, fim, hora, esperado):
    from datetime import time

    silencio = Silencio(ativo=True, inicio=inicio, fim=fim)
    assert silencio.cobre(time.fromisoformat(hora)) is esperado


def test_horario_de_silencio_registra_sem_tocar(motor):
    motor.salvar_preferencias(PreferenciasAlertas(silencio=Silencio(ativo=True)))
    motor.relogio_teste["agora"] = MADRUGADA
    alerta = _condicao(motor, True)
    assert alerta.silencioso is True
    assert motor.listar()[0].silencioso is True


def test_silencio_nunca_cala_alertas_de_seguranca(motor):
    motor.salvar_preferencias(PreferenciasAlertas(silencio=Silencio(ativo=True)))
    motor.relogio_teste["agora"] = MADRUGADA
    for categoria in ("tx", "protecao"):
        alerta = motor.disparar(
            categoria=categoria, nivel=Nivel.PERIGO, titulo="Perigo", mensagem="x"
        )
        assert alerta.silencioso is False
        assert alerta.seguranca is True


def test_categoria_desativada_nao_gera_alerta(motor):
    motor.salvar_preferencias(PreferenciasAlertas(categorias_desativadas=["conectividade"]))
    assert _condicao(motor, True) is None
    assert motor.listar() == []


@pytest.mark.parametrize("categoria", ["tx", "protecao"])
def test_alertas_de_seguranca_nao_podem_ser_desativados(categoria):
    with pytest.raises(ValidationError, match="segurança"):
        PreferenciasAlertas(categorias_desativadas=[categoria])


def test_preferencias_recusam_categoria_e_horario_invalidos():
    with pytest.raises(ValidationError, match="desconhecida"):
        PreferenciasAlertas(categorias_desativadas=["inexistente"])
    with pytest.raises(ValidationError, match="horário inválido"):
        Silencio(inicio="25:00")


def test_preferencias_sao_gravadas_no_arquivo(motor, settings):
    preferencias = PreferenciasAlertas(
        categorias_desativadas=["dx"], silencio=Silencio(ativo=True, inicio="23:00"), som=False
    )
    motor.salvar_preferencias(preferencias)
    assert carregar_preferencias(settings.data_dir) == preferencias


def test_marcar_lidos(motor):
    a = motor.disparar(categoria="sistema", nivel=Nivel.INFO, titulo="a", mensagem="")
    motor.disparar(categoria="sistema", nivel=Nivel.INFO, titulo="b", mensagem="")
    assert motor.nao_lidos() == 2
    assert motor.marcar_lidos([a.id]) == 1
    assert motor.nao_lidos() == 1
    assert [x.titulo for x in motor.listar(so_nao_lidos=True)] == ["b"]
    assert motor.marcar_lidos() == 1
    assert motor.nao_lidos() == 0
    assert motor.listar()[0].lido_em == TARDE


def test_em_demonstracao_o_alerta_e_simulado(settings):
    engine = criar_engine(settings.data_dir)
    migrar(engine)
    motor = MotorAlertas(
        Barramento(demo=True), criar_sessoes(engine), settings.data_dir, "America/Sao_Paulo"
    )
    alerta = motor.disparar(categoria="sistema", nivel=Nivel.INFO, titulo="t", mensagem="")
    assert alerta.natureza is Natureza.SIMULADO
    engine.dispose()


async def test_internet_fora_avisa_depois_de_duas_falhas_e_avisa_a_volta(contexto):
    respostas = iter([None, None, None, 20.0])

    async def verificar():
        return next(respostas)

    modulo = SystemModule(verificar_internet=verificar, intervalo_internet=0)
    await modulo.coletar(contexto)
    assert contexto.alertas.listar() == []
    await modulo.coletar(contexto)
    await modulo.coletar(contexto)
    assert [a.titulo for a in contexto.alertas.listar()] == ["Sem conexão com a internet"]
    await modulo.coletar(contexto)
    titulos = [a.titulo for a in contexto.alertas.listar()]
    assert titulos == ["Internet restabelecida", "Sem conexão com a internet"]


def test_temperatura_alta_com_histerese(contexto):
    modulo = SystemModule()
    for temperatura in (70, 81, 79, 76, 82):
        modulo.alertar_temperatura(contexto, temperatura)
    assert [a.titulo for a in contexto.alertas.listar()] == ["CPU quente: 81 °C"]
    modulo.alertar_temperatura(contexto, 60)
    assert contexto.alertas.listar()[0].titulo == "Temperatura da CPU normalizada"


class SempreFalha(StationModule):
    nome = "quebrado"

    async def executar(self, contexto):
        raise RuntimeError("sem placa")


async def test_supervisor_avisa_uma_vez_por_sequencia_de_falhas(contexto):
    supervisor = Supervisor([SempreFalha()], contexto, espera_inicial=0.01, espera_maxima=0.01)
    supervisor.iniciar()
    # Espera alguns reinícios sem depender da velocidade da máquina (no CI do
    # Windows, 0,2 s chegou a dar só um).
    limite = asyncio.get_running_loop().time() + 10
    while supervisor.reinicios.get("quebrado", 0) <= 3:
        assert asyncio.get_running_loop().time() < limite, "o supervisor não reiniciou o módulo"
        await asyncio.sleep(0.02)
    await supervisor.parar()
    assert supervisor.reinicios["quebrado"] > 3
    alertas = contexto.alertas.listar()
    assert len(alertas) == 1
    assert alertas[0].titulo == "Módulo quebrado com falha"
    assert "sem placa" in alertas[0].mensagem


def test_api_de_alertas(settings, na_estacao):
    app = create_app(settings)
    with TestClient(app, **na_estacao) as cliente:
        categorias = cliente.get("/api/v1/alertas/categorias").json()
        assert {c["id"] for c in categorias if c["seguranca"]} == {"tx", "protecao"}

        teste = cliente.post("/api/v1/alertas/teste")
        assert teste.status_code == 200
        assert teste.json()["titulo"] == "Alerta de teste"
        assert cliente.get("/api/v1/alertas/resumo").json()["nao_lidos"] == 1

        lista = cliente.get("/api/v1/alertas").json()
        assert lista[0]["id"] == teste.json()["id"]
        assert cliente.post("/api/v1/alertas/lidos", json={}).json() == {"marcados": 1}
        assert cliente.get("/api/v1/alertas", params={"nao_lidos": True}).json() == []

        recusa = cliente.put(
            "/api/v1/alertas/preferencias", json={"categorias_desativadas": ["tx"]}
        )
        assert recusa.status_code == 422
        ok = cliente.put(
            "/api/v1/alertas/preferencias",
            json={"categorias_desativadas": ["sistema"], "silencio": {"ativo": True}},
        )
        assert ok.status_code == 200
        assert cliente.post("/api/v1/alertas/teste").status_code == 409
    app.state.engine.dispose()
