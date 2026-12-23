# SPDX-License-Identifier: GPL-3.0-or-later
"""DX Monitor, entrega 4d: indicativos e países procurados e "fui spotado"."""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from hamstation.core.fontes import Fonte
from hamstation.main import create_app
from hamstation.modules.dx import DxModule
from hamstation.modules.dx.arquivo import ArquivoSpots
from hamstation.modules.dx.paises import Paises
from hamstation.modules.dx.procurados import (
    Procurados,
    VigiaDx,
    indicativo_procurado,
    salvar_procurados,
)
from hamstation.modules.dx.spots import ler_spot

AGORA = datetime(2026, 12, 17, 17, 40, 30, tzinfo=UTC)
CTY = Path(__file__).parent / "dados" / "cty" / "cty.dat"
PAISES = Paises.ler(CTY.read_text(encoding="utf-8"))


def _spot(linha: str, agora: datetime = AGORA):
    modulo = DxModule("x", 23)
    modulo.paises = PAISES
    return modulo.classificar(ler_spot(linha, agora))


def _vigia(tmp_path, relogio=lambda: AGORA, **procurados):
    salvar_procurados(tmp_path, Procurados(**procurados))
    return VigiaDx(tmp_path, relogio)


@pytest.mark.parametrize(
    ("indicativo", "lista", "esperado"),
    [
        ("K1ABC", ["K1ABC"], "K1ABC"),
        ("K1ABC/P", ["K1ABC"], "K1ABC"),
        ("KH6/K1ABC", ["K1ABC"], "K1ABC"),
        ("K1ABCD", ["K1ABC"], None),
        ("3Y0J", ["3Y0*"], "3Y0*"),
        ("VP8/3Y0J", ["3Y0*"], "3Y0*"),
        ("HK1ABC", ["K1*"], None),
    ],
)
def test_indicativo_procurado(indicativo, lista, esperado):
    assert indicativo_procurado(indicativo, lista) == esperado


def test_validacao_das_preferencias():
    p = Procurados(indicativos=[" k1abc ", "K1ABC", "3y0*", ""], paises=["Japan", "japan"])
    assert p.indicativos == ["K1ABC", "3Y0*"]
    assert p.paises == ["Japan"]
    assert Procurados(faixas=["10m", "160m"]).faixas == ["160m", "10m"]
    for ruim in ({"indicativos": ["K1 ABC"]}, {"indicativos": ["*"]}, {"faixas": ["11m"]}):
        with pytest.raises(ValidationError):
            Procurados(**ruim)
    with pytest.raises(ValidationError):
        Procurados(intervalo_min=1)


def test_avisa_procurado_uma_vez_por_banda_no_intervalo(tmp_path):
    agora = [AGORA]
    vigia = _vigia(tmp_path, lambda: agora[0], indicativos=["K1ABC"])
    linha = "DX de PY1XX:     14025.0  K1ABC        CW 599                        1740Z"
    [alerta] = vigia.avaliar(_spot(linha), "PY2TESTE")
    assert alerta["categoria"] == "dx"
    assert alerta["titulo"] == "K1ABC no ar em 20m"
    assert "14.025,0 kHz CW" in alerta["mensagem"]
    assert "United States" in alerta["mensagem"]
    assert "indicativo K1ABC" in alerta["mensagem"]
    # Mesmo indicativo e banda: espera o intervalo.
    assert vigia.avaliar(_spot(linha), "PY2TESTE") == []
    # Outra banda avisa.
    outra = "DX de PY1XX:     7025.0  K1ABC        CW 599                        1740Z"
    assert len(vigia.avaliar(_spot(outra), "PY2TESTE")) == 1
    # Passado o intervalo, avisa de novo.
    agora[0] = AGORA + timedelta(minutes=31)
    depois = linha.replace("1740Z", "1811Z")
    assert len(vigia.avaliar(_spot(depois, agora[0]), "PY2TESTE")) == 1


def test_pais_banda_skimmer_e_spot_antigo(tmp_path):
    vigia = _vigia(tmp_path, paises=["Japan"], faixas=["15m"], incluir_skimmers=False)
    japao_15 = "DX de PY1XX:     21025.0  JA1XYZ       CW                            1739Z"
    japao_20 = "DX de PY1XX:     14025.0  JA1XYZ       CW                            1739Z"
    skimmer = "DX de LU1XX-#:  21030.0  JA2XYZ   CW 12 dB 25 WPM CQ  1739Z"
    antigo = "DX de PY1XX:     21025.0  JA3XYZ       CW                            1700Z"
    assert vigia.avaliar(_spot(japao_15), "PY2TESTE")[0]["dados"]["motivo"] == "país Japan"
    assert vigia.avaliar(_spot(japao_20), "PY2TESTE") == []
    assert vigia.avaliar(_spot(skimmer), "PY2TESTE") == []
    assert vigia.avaliar(_spot(antigo), "PY2TESTE") == []


def test_fui_spotado(tmp_path):
    vigia = _vigia(tmp_path)
    linha = "DX de DL1XX-#:  14025.0  PY2TESTE/P   CW 12 dB 25 WPM CQ  1740Z"
    [alerta] = vigia.avaliar(_spot(linha), "PY2TESTE")
    assert alerta["categoria"] == "spotado"
    assert alerta["titulo"] == "Você foi spotado em 20m"
    assert "skimmer DL1XX ouviu PY2TESTE/P" in alerta["mensagem"]
    assert "12 dB" in alerta["mensagem"]
    assert vigia.avaliar(_spot(linha), "PY2TESTE") == []
    desligado = _vigia(tmp_path / "b", avisar_spotado=False)
    assert desligado.avaliar(_spot(linha), "PY2TESTE") == []


def test_vigia_rele_o_arquivo_quando_muda(tmp_path):
    vigia = _vigia(tmp_path)
    linha = "DX de PY1XX:     14025.0  K1ABC        CW 599                        1740Z"
    assert vigia.avaliar(_spot(linha), "PY2TESTE") == []
    salvar_procurados(tmp_path, Procurados(indicativos=["K1ABC"]))
    caminho = tmp_path / "dx_procurados.json"
    os.utime(caminho, (caminho.stat().st_atime, caminho.stat().st_mtime + 10))
    vigia.recarregar(forcar=True)
    assert len(vigia.avaliar(_spot(linha), "PY2TESTE")) == 1
    # Arquivo com erro: mantém o que valia.
    caminho.write_text("{ruim", encoding="utf-8")
    vigia.recarregar(forcar=True)
    assert vigia.erro and vigia.procurados.indicativos == ["K1ABC"]


def test_modulo_dispara_alerta_e_guarda_posicao(contexto):
    salvar_procurados(contexto.settings.data_dir, Procurados(paises=["Japan"]))
    agora = datetime.now(UTC)
    modulo = DxModule("x", 23, relogio=lambda: agora)
    modulo.paises = PAISES
    contexto.fontes.registrar(Fonte(id="dx.cluster", nome="DX", modulo="dx", descricao=""))
    arquivo = ArquivoSpots(contexto.sessoes)
    hhmm = agora.strftime("%H%M")
    spot = modulo.receber(contexto, arquivo, f"DX de PY1XX:  21025.0  JA1XYZ   CW  {hhmm}Z")
    assert spot is not None and spot.lat == pytest.approx(36.4)
    assert spot.lon == pytest.approx(138.38)
    [alerta] = contexto.alertas.listar()
    assert alerta.categoria == "dx" and alerta.titulo == "JA1XYZ no ar em 15m"
    modulo._gravar(arquivo, forcar=True)
    [guardado] = arquivo.recentes(10, 1, None)
    assert guardado.lat == pytest.approx(36.4)


def test_api_procurados_e_paises(settings, na_estacao):
    with TestClient(create_app(settings, modulos=[]), **na_estacao) as cliente:
        assert cliente.get("/api/v1/dx/procurados").json()["indicativos"] == []
        resposta = cliente.put(
            "/api/v1/dx/procurados",
            json={"indicativos": ["k1abc"], "paises": ["Japan"], "faixas": ["20m"]},
        )
        assert resposta.status_code == 200
        assert cliente.get("/api/v1/dx/procurados").json()["indicativos"] == ["K1ABC"]
        assert cliente.put("/api/v1/dx/procurados", json={"faixas": ["11m"]}).status_code == 422
        assert cliente.get("/api/v1/dx/paises").json() == []
