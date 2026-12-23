# SPDX-License-Identifier: GPL-3.0-or-later
"""Registro do estado das fontes de dados."""

from fastapi.testclient import TestClient

from hamstation.core.eventos import Barramento
from hamstation.core.fontes import EstadoFonte, Fonte, RegistroFontes
from hamstation.main import create_app


def _registro():
    barramento = Barramento()
    registro = RegistroFontes(barramento)
    registro.registrar(Fonte(id="noaa.kp", nome="NOAA Kp", modulo="propagacao", intervalo_s=300))
    return registro, barramento


def test_fonte_nova_aguarda_primeira_leitura():
    registro, _ = _registro()
    (fonte,) = registro.listar()
    assert fonte.estado is EstadoFonte.AGUARDANDO
    assert fonte.ultima_atualizacao is None


def test_sucesso_marca_horario_e_proximo_ciclo():
    registro, barramento = _registro()
    assinatura = barramento.assinar(["sistema.fontes.*"])
    registro.sucesso("noaa.kp")
    (fonte,) = registro.listar()
    assert fonte.estado is EstadoFonte.OK
    assert (fonte.proxima_atualizacao - fonte.ultima_atualizacao).total_seconds() == 300
    assert assinatura.fila.get_nowait().dados["estado"] == "ok"


def test_falhas_seguidas_e_recuperacao():
    registro, _ = _registro()
    registro.falha("noaa.kp", "HTTP 503")
    registro.falha("noaa.kp", "tempo esgotado")
    (fonte,) = registro.listar()
    assert fonte.estado is EstadoFonte.ERRO
    assert fonte.falhas_seguidas == 2
    assert fonte.ultimo_erro == "tempo esgotado"
    registro.sucesso("noaa.kp")
    (fonte,) = registro.listar()
    assert fonte.estado is EstadoFonte.OK
    assert fonte.falhas_seguidas == 0
    assert fonte.ultimo_erro == "tempo esgotado", "o último erro continua visível"


def test_registrar_duas_vezes_nao_apaga_o_estado():
    registro, _ = _registro()
    registro.sucesso("noaa.kp")
    registro.registrar(Fonte(id="noaa.kp", nome="NOAA Kp", modulo="propagacao"))
    assert registro.listar()[0].estado is EstadoFonte.OK


def test_api_lista_as_fontes_do_modulo_system(settings):
    app = create_app(settings)
    with TestClient(app) as cliente:
        import time

        for _ in range(50):
            fontes = cliente.get("/api/v1/fontes").json()
            if len(fontes) == 2 and all(f["estado"] == "ok" for f in fontes):
                break
            time.sleep(0.05)
    assert {f["id"] for f in fontes} == {"system.computador", "system.internet"}
    assert all(f["estado"] == "ok" for f in fontes)
    app.state.engine.dispose()
