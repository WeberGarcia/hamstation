# SPDX-License-Identifier: GPL-3.0-or-later
"""Barramento de eventos."""

import pytest

from hamstation.core.eventos import Barramento, Mensagem, Natureza, topico_combina


@pytest.mark.parametrize(
    "padrao,topico,esperado",
    [
        ("*", "dx.spot", True),
        ("dx.*", "dx.spot", True),
        ("dx.*", "dxcluster.spot", False),
        ("dx.spot", "dx.spot", True),
        ("dx.spot", "dx.spots", False),
    ],
)
def test_topico_combina(padrao, topico, esperado):
    assert topico_combina(padrao, topico) is esperado


def test_entrega_so_para_quem_assinou():
    barramento = Barramento()
    dx = barramento.assinar(["dx.*"])
    sol = barramento.assinar(["solar.kp"])
    barramento.publicar(Mensagem(topico="dx.spot", fonte="teste"))
    assert dx.fila.qsize() == 1
    assert sol.fila.qsize() == 0


def test_cliente_lento_perde_as_mais_antigas():
    barramento = Barramento(tamanho_fila=3)
    assinatura = barramento.assinar(["*"])
    for i in range(5):
        barramento.publicar(Mensagem(topico="t", fonte="teste", dados={"i": i}))
    recebidas = [assinatura.fila.get_nowait().dados["i"] for _ in range(3)]
    assert recebidas == [2, 3, 4]
    assert assinatura.descartadas == 2


def test_modo_demonstracao_marca_tudo_como_simulado():
    barramento = Barramento(demo=True)
    assinatura = barramento.assinar(["*"])
    barramento.publicar(Mensagem(topico="t", fonte="teste", natureza=Natureza.MEDIDO))
    assert assinatura.fila.get_nowait().natureza is Natureza.SIMULADO
    assert barramento.ultimas(["*"])[0].natureza is Natureza.SIMULADO


def test_ultimas_guarda_o_valor_mais_recente_por_topico():
    barramento = Barramento()
    barramento.publicar(Mensagem(topico="a", fonte="x", dados={"v": 1}))
    barramento.publicar(Mensagem(topico="a", fonte="x", dados={"v": 2}))
    barramento.publicar(Mensagem(topico="b", fonte="x"))
    assert [m.dados.get("v") for m in barramento.ultimas(["a"])] == [2]
    assert [m.topico for m in barramento.ultimas(["*"])] == ["a", "b"]


def test_cancelar_assinatura():
    barramento = Barramento()
    assinatura = barramento.assinar(["*"])
    barramento.cancelar(assinatura)
    barramento.publicar(Mensagem(topico="t", fonte="teste"))
    assert assinatura.fila.empty()
