# SPDX-License-Identifier: GPL-3.0-or-later
"""Regras de repetidora no hotspot duplex (Ato 3448/2026, item 10.5; R11, ADR 0007)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hamstation.main import create_app
from hamstation.modules.mmdvm import repetidora

EXEMPLO = Path(__file__).parent / "dados" / "mmdvm" / "mmdvmhost"


def _arquivo(tmp_path: Path, texto: str) -> Path:
    caminho = tmp_path / "MMDVM.ini"
    caminho.write_text(texto, encoding="utf-8")
    return caminho


def _regra(resultado: dict, inicio: str) -> dict:
    return next(r for r in resultado["regras"] if r["regra"].startswith(inicio))


def test_exemplo_atende_todas_as_regras():
    resultado = repetidora.conferir(EXEMPLO)
    assert resultado["aplica"] is True and resultado["faltando"] == 0
    assert [r["situacao"] for r in resultado["regras"]] == ["ok"] * 6
    assert {r["referencia"] for r in resultado["regras"]} >= {
        "Ato 3448/2026, item 10.5.1",
        "Ato 3448/2026, item 10.5.2",
        "Ato 3448/2026, item 10.5.3",
        "Ato 3448/2026, item 10.5.5",
        "Ato 926/2024, item 6.10",
    }


def test_simplex_nao_e_repetidora(tmp_path):
    texto = EXEMPLO.read_text().replace("Duplex=1", "Duplex=0")
    resultado = repetidora.conferir(_arquivo(tmp_path, texto))
    assert resultado["aplica"] is False and "simplex" in resultado["motivo"]
    assert resultado["regras"] == []


@pytest.mark.parametrize(
    ("troca", "regra", "trecho"),
    [
        (("[CW Id]\nEnable=1", "[CW Id]\nEnable=0"), "Identificação", "desligado"),
        (("Time=10", "Time=90"), "Identificação", "Time=90"),
        (("TXHang=4\n", "TXHang=8\n"), "No máximo 5 s", "TXHang=8"),
        (("Timeout=180", "Timeout=0"), "Desligamento", "desligado"),
        (("Timeout=180", "Timeout=900"), "Desligamento", "900 s"),
        (("SelfOnly=0\nTXHang=4\n", "SelfOnly=1\nTXHang=4\n"), "Acesso", "SelfOnly=1"),
    ],
)
def test_regra_que_falta_e_apontada(tmp_path, troca, regra, trecho):
    texto = EXEMPLO.read_text()
    assert troca[0] in texto
    resultado = repetidora.conferir(_arquivo(tmp_path, texto.replace(troca[0], troca[1], 1)))
    r = _regra(resultado, regra)
    assert r["situacao"] == "falta" and trecho in r["detalhe"]
    assert resultado["faltando"] >= 1


def test_sem_valor_pede_conferencia(tmp_path):
    texto = EXEMPLO.read_text().replace("TXHang=4\n", "")
    r = _regra(repetidora.conferir(_arquivo(tmp_path, texto)), "No máximo 5 s")
    assert r["situacao"] == "conferir" and "padrão do MMDVMHost" in r["detalhe"]


def test_fm_usa_as_chaves_da_secao_fm(tmp_path):
    texto = EXEMPLO.read_text() + "\n[FM]\nEnable=1\nCallsignTime=10\nTimeout=180\nHangTime=7\n"
    resultado = repetidora.conferir(_arquivo(tmp_path, texto))
    r = _regra(resultado, "No máximo 5 s")
    assert r["situacao"] == "falta" and "[FM] HangTime=7 s" in r["detalhe"]


def test_lista_de_acesso_e_restricao(tmp_path):
    dstar = "[D-Star]\nEnable=1\nWhiteList=PY1ABC"
    texto = EXEMPLO.read_text().replace("[D-Star]\nEnable=0", dstar)
    r = _regra(repetidora.conferir(_arquivo(tmp_path, texto)), "Acesso")
    assert r["situacao"] == "falta" and "[D-Star] WhiteList" in r["detalhe"]


def test_resultado_nao_vaza_segredos():
    texto = str(repetidora.conferir(EXEMPLO))
    assert "segredo" not in texto and "usuario-mqtt" not in texto


def test_rota_da_repetidora(settings):
    settings.mmdvm_ini = EXEMPLO
    with TestClient(create_app(settings, modulos=[]), client=("127.0.0.1", 50000)) as cliente:
        r = cliente.get("/api/v1/hotspot/repetidora")
    assert r.status_code == 200 and r.json()["aplica"] is True


def test_rota_sem_arquivo(settings, tmp_path):
    settings.mmdvm_ini = tmp_path / "nao-existe"
    with TestClient(create_app(settings, modulos=[]), client=("127.0.0.1", 50000)) as cliente:
        r = cliente.get("/api/v1/hotspot/repetidora")
    assert r.status_code == 200
    assert r.json()["aplica"] is False and "não encontrado" in r.json()["motivo"]
