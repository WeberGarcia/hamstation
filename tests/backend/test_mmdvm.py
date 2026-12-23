# SPDX-License-Identifier: GPL-3.0-or-later
"""Hotspot MMDVM (Fase 6, entrega 6a): leitura do log e da configuração.

``dados/mmdvm/MMDVM-2026-12-21.log`` segue o formato das mensagens do
MMDVMHost (conferido no código do g4klx/MMDVMHost), com indicativos fictícios
(prefixo Q). ``dados/mmdvm/mmdvmhost`` imita o arquivo do Pi-Star, com senhas
falsas que nunca podem aparecer no resumo.
"""

import asyncio
import contextlib
import json
import random
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from hamstation.core.config import Settings
from hamstation.main import create_app
from hamstation.modules.mmdvm import MmdvmModule, ini, linhas
from hamstation.modules.mmdvm.demo import Simulador
from hamstation.modules.mmdvm.leitor import LeitorLog
from hamstation.modules.mmdvm.painel import Painel, classificar

DADOS = Path(__file__).parent / "dados" / "mmdvm"
LOG = DADOS / "MMDVM-2026-12-21.log"
LINHAS = LOG.read_text().splitlines()
T = datetime(2026, 12, 21, 15, 20, tzinfo=UTC)
RJ = ZoneInfo("America/Sao_Paulo")


def _linha(trecho: str) -> linhas.Evento:
    evento = linhas.ler(next(x for x in LINHAS if trecho in x))
    assert evento is not None
    return evento


def test_cabecalho_de_voz_da_rede_no_slot_2():
    e = _linha("received network voice header from Q1ABC")
    assert e.hora == datetime(2026, 12, 21, 15, 0, 1, 234000, tzinfo=UTC)
    assert (e.tipo, e.modo, e.slot, e.canal, e.origem) == ("inicio", "DMR", 2, "DMR2", "rede")
    assert (e.de, e.para, e.grupo) == ("Q1ABC", "724", True)


def test_fim_de_rf_com_ber_e_rssi():
    e = _linha("received RF end of voice transmission from Q2DEF")
    assert (e.tipo, e.origem, e.slot) == ("fim", "rf", 1)
    assert (e.duracao_s, e.ber_pct, e.rssi_dbm, e.perda_pct) == (12.3, 0.4, -74, None)


def test_fim_da_rede_com_perda():
    e = _linha("network end of voice transmission from Q1ABC")
    assert (e.duracao_s, e.perda_pct, e.ber_pct) == (8.3, 2.0, 0.0)


def test_chamada_privada_e_rejeicao():
    privada = _linha("from Q3GHI to 7240002")
    assert (privada.para, privada.grupo) == ("7240002", False)
    rejeitado = _linha("rejected for using TG")
    assert (rejeitado.tipo, rejeitado.de, rejeitado.para) == ("rejeitado", "7240001", "9990")


def test_ysf_com_indicativo_preenchido_e_refletor():
    rf = _linha("YSF, received RF end of transmission")
    assert (rf.canal, rf.de, rf.para, rf.ber_pct) == ("YSF", "Q5JKL", "DG-ID 0", 3.4)
    rede = _linha("YSF, received network end of transmission")
    assert (rede.de, rede.para, rede.via, rede.perda_pct) == ("Q7MNO", "DG-ID 0", "YSF724", 0.0)


def test_p25_nxdn_e_dstar():
    p25 = _linha("P25, network end of transmission")
    assert (p25.tipo, p25.origem, p25.para, p25.perda_pct) == ("fim", "rede", "10200", 1.0)
    nxdn = _linha("NXDN, received RF end of transmission")
    assert (nxdn.ber_pct, nxdn.rssi_dbm) == (1.2, -85)
    dstar = _linha("D-Star, received network header")
    assert (dstar.de, dstar.para, dstar.via) == ("Q9VWX /ID51", "CQCQCQ", "REF001 C")


def test_firmware_versao_e_linhas_ignoradas():
    assert _linha("protocol version").texto.startswith("MMDVM_HS_Dual_Hat-v1.6.1")
    assert _linha("is starting").texto == "20230530"
    assert linhas.ler(next(x for x in LINHAS if "data header" in x)) is None
    assert linhas.ler(next(x for x in LINHAS if "Embedded LC" in x)) is None
    assert linhas.ler("lixo sem formato") is None


def test_versoes_novas_do_mmdvm_host():
    inicio = "I: 2026-12-21 10:00:00.000 MMDVM-Host-20261219"
    assert linhas.ler(f"{inicio} is starting").tipo == "partida"
    assert linhas.ler(f"{inicio} has stopped").tipo == "parada"


@pytest.mark.parametrize(
    ("ber", "perda", "nota"),
    [
        (0.0, None, "bom"),
        (1.5, None, "regular"),
        (3.4, None, "ruim"),
        (0.0, 7, "ruim"),
        (None, 2, "regular"),
        (None, None, None),
    ],
)
def test_classificacao_da_qualidade(ber, perda, nota):
    assert classificar(ber, perda) == nota


def _painel() -> Painel:
    painel = Painel(RJ)
    for texto in LINHAS:
        if (e := linhas.ler(texto)) is not None:
            painel.aplicar(e)
    return painel


def test_painel_monta_historico_por_slot_e_resumo_do_dia():
    painel = _painel()
    resumo = painel.resumo(T)
    assert resumo["no_ar"] == {}
    ultimas = resumo["ultimas"]
    assert [u["resultado"] for u in ultimas] == [
        "esgotado",
        "ok",
        "ok",
        "ok",
        "ok",
        "ok",
        "perdida",
        "rejeitado",
        "ok",
        "ok",
    ]
    slot2 = [u for u in ultimas if u["canal"] == "DMR2"]
    assert (slot2[0]["de"], slot2[0]["perda_pct"], slot2[0]["qualidade"]) == ("Q3GHI", 7, "ruim")
    # A "late entry" da mesma chamada não abre uma segunda transmissão.
    assert len([u for u in slot2 if u["de"] == "Q1ABC"]) == 1
    assert slot2[1]["qualidade"] == "regular" and slot2[1]["duracao_s"] == 8.3
    esgotada = ultimas[0]
    assert (esgotada["de"], esgotada["duracao_s"]) == ("Q2DEF", 180.0)
    assert resumo["firmware"].startswith("MMDVM_HS_Dual_Hat")
    assert resumo["dia"] == {
        "data": "2026-12-21",
        "transmissoes": 9,
        "rf": 4,
        "rede": 5,
        "minutos": round((8.3 + 12.3 + 4.5 + 5 + 6 + 3 + 4 + 3 + 180) / 60, 1),
        "indicativos": 8,
        "ber_medio_rf": round((0.4 + 3.4 + 1.2) / 3, 2),
    }


def test_no_ar_e_expiracao_sem_linha_de_fim():
    painel = Painel(RJ)
    painel.aplicar(
        linhas.ler(
            "M: 2026-12-21 15:00:01.000 DMR Slot 1, received RF voice header from Q2DEF to TG 91"
        )
    )
    assert painel.resumo(T)["no_ar"]["DMR1"]["resultado"] == "no_ar"
    assert not painel.expirar(datetime(2026, 12, 21, 15, 2, tzinfo=UTC))
    assert painel.expirar(datetime(2026, 12, 21, 15, 10, tzinfo=UTC))
    assert painel.resumo(T)["ultimas"][0]["resultado"] == "sem_fim"


def test_dia_do_resumo_segue_o_fuso_da_estacao():
    painel = Painel(RJ)
    # 01:00 UTC de 22/12 ainda é 21/12 no Rio de Janeiro.
    painel.aplicar(
        linhas.ler(
            "M: 2026-12-22 01:00:05.000 DMR Slot 2, received network end of voice transmission "
            "from Q1ABC to TG 724, 5.0 seconds, 0% packet loss, BER: 0.0%"
        )
    )
    assert painel.resumo(datetime(2026, 12, 22, 1, 10, tzinfo=UTC))["dia"]["data"] == "2026-12-21"
    assert painel.resumo(datetime(2026, 12, 22, 4, 0, tzinfo=UTC))["dia"] is None


def test_resumo_da_configuracao_sem_segredos():
    resumo = ini.ler(DADOS / "mmdvmhost")
    assert resumo["indicativo"] == "Q1ABC" and resumo["dmr_id"] == 7240001
    assert (resumo["duplex"], resumo["rx_hz"], resumo["tx_hz"]) == (True, 434_200_000, 439_200_000)
    assert resumo["modos"] == ["DMR", "YSF"] and resumo["redes"] == ["DMR", "YSF"]
    assert resumo["display"] == "OLED" and resumo["porta_modem"] == "/dev/ttyAMA0"
    assert resumo["log"] == {"pasta": "/var/log/pi-star", "prefixo": "MMDVM", "rotacao": True}
    texto = json.dumps(resumo)
    for segredo in ("segredo-nao-pode-vazar", "outro-segredo", "usuario-mqtt", "Password"):
        assert segredo not in texto


def test_configuracao_do_mmdvm_host_novo_traz_frequencias_no_modem(tmp_path):
    arquivo = tmp_path / "MMDVM-Host.ini"
    arquivo.write_text(
        "[General]\nCallsign=Q1ABC\nDuplex=0\n[Modem]\nRXFrequency=435000000\n"
        "TXFrequency=435000000\nUARTPort=/dev/ttyAMA0\n[DMR]\nEnable=1\n"
    )
    resumo = ini.ler(arquivo)
    assert (resumo["duplex"], resumo["rx_hz"], resumo["tx_hz"]) == (False, 435_000_000, 435_000_000)
    assert resumo["porta_modem"] == "/dev/ttyAMA0"
    arquivo.write_text("sem seção nenhuma\n")
    with pytest.raises(ValueError):
        ini.ler(arquivo)


def test_leitor_acompanha_o_arquivo_e_troca_na_virada_do_dia(tmp_path):
    agora = [datetime(2026, 12, 21, 23, 59, tzinfo=UTC)]
    leitor = LeitorLog(tmp_path, "MMDVM", relogio=lambda: agora[0])
    assert not leitor.existe() and leitor.ler_novas() == []
    hoje = tmp_path / "MMDVM-2026-12-21.log"
    hoje.write_text("linha 1\nlinha 2\nmeia")
    assert leitor.ler_novas() == ["linha 1", "linha 2"]
    with hoje.open("a") as f:
        f.write(" linha\nlinha 4\n")
    assert leitor.ler_novas() == ["meia linha", "linha 4"]
    with hoje.open("a") as f:
        f.write("ultima de ontem\n")
    agora[0] += timedelta(minutes=2)
    (tmp_path / "MMDVM-2026-12-22.log").write_text("primeira de hoje\n")
    assert leitor.ler_novas() == ["ultima de ontem", "primeira de hoje"]


def test_leitor_sem_rotacao_e_arquivo_recriado(tmp_path):
    leitor = LeitorLog(tmp_path, "MMDVM", rotacao=False)
    arquivo = tmp_path / "MMDVM.log"
    arquivo.write_text("a\nb\n")
    assert leitor.ler_novas() == ["a", "b"]
    arquivo.write_text("c\n")
    assert leitor.ler_novas() == ["c"]


def test_simulador_gera_linhas_que_o_leitor_entende():
    sim = Simulador("PY2TESTE", random.Random(7))  # noqa: S311
    painel = Painel(RJ)
    inicio = datetime(2026, 12, 21, 15, 0, tzinfo=UTC)
    for s in range(0, 900):
        for texto in sim.linhas(inicio + timedelta(seconds=s)):
            evento = linhas.ler(texto)
            assert evento is not None, texto
            painel.aplicar(evento)
    resumo = painel.resumo(inicio + timedelta(seconds=900))
    canais = {u["canal"] for u in resumo["ultimas"]}
    assert canais == {"DMR1", "DMR2"}
    assert all(u["de"].startswith("Q") or u["de"] == "PY2TESTE" for u in resumo["ultimas"])
    assert "simulado" in resumo["firmware"]


def _modulo_lendo(tmp_path: Path, agora: datetime) -> MmdvmModule:
    pasta = tmp_path / "log"
    pasta.mkdir()
    shutil.copy(LOG, pasta / LOG.name)
    return MmdvmModule(arquivo_ini=tmp_path / "nao-existe", pasta_log=pasta, relogio=lambda: agora)


def test_modulo_le_o_log_e_publica(tmp_path, contexto):
    modulo = _modulo_lendo(tmp_path, T)
    modulo.registrar_fonte(contexto)
    assert modulo.passo(contexto)
    resumo = modulo.resumo(T)
    assert resumo["leitura"] == "lendo" and resumo["fonte"] == "log do MMDVMHost"
    assert resumo["config"] is None
    assert len(resumo["ultimas"]) == 10
    assert resumo["arquivo_log"].endswith("MMDVM-2026-12-21.log")
    assert not modulo.passo(contexto)  # nada novo


def test_modulo_sem_mmdvmhost_diz_por_que(tmp_path, contexto, monkeypatch):
    monkeypatch.setattr("hamstation.modules.mmdvm.modulo.PASTAS_LOG_PADRAO", (tmp_path / "x",))
    modulo = MmdvmModule(arquivo_ini=tmp_path / "nao-existe", relogio=lambda: T)
    modulo.registrar_fonte(contexto)
    modulo.passo(contexto)
    resumo = modulo.resumo(T)
    assert resumo["leitura"] == "sem_mmdvmhost"
    assert resumo["leitura_texto"] == "MMDVMHost não encontrado neste computador"
    fonte = next(f for f in contexto.fontes.listar() if f.id == "mmdvm.log")
    assert fonte.estado == "erro"


def test_modulo_usa_a_pasta_do_arquivo_de_configuracao(tmp_path, contexto):
    pasta = tmp_path / "logs-do-host"
    pasta.mkdir()
    shutil.copy(LOG, pasta / "HOST-2026-12-21.log")
    arquivo = tmp_path / "mmdvmhost"
    texto = (DADOS / "mmdvmhost").read_text().replace("/var/log/pi-star", str(pasta))
    arquivo.write_text(texto.replace("FileRoot=MMDVM", "FileRoot=HOST"))
    modulo = MmdvmModule(arquivo_ini=arquivo, relogio=lambda: T)
    modulo.registrar_fonte(contexto)
    modulo.passo(contexto)
    resumo = modulo.resumo(T)
    assert resumo["leitura"] == "lendo" and resumo["config"]["indicativo"] == "Q1ABC"
    assert len(resumo["ultimas"]) == 10


def test_modulo_em_demonstracao(contexto):
    agora = [T]
    modulo = MmdvmModule(demo=True, relogio=lambda: agora[0], rng=random.Random(3))  # noqa: S311
    modulo.registrar_fonte(contexto)
    for _ in range(120):
        modulo.passo(contexto)
        agora[0] += timedelta(seconds=1)
    resumo = modulo.resumo(agora[0])
    assert resumo["leitura"] == "demonstracao" and resumo["fonte"] == "demonstração"
    assert resumo["config"]["duplex"] is True
    assert resumo["config"]["indicativo"] == contexto.estacao.indicativo
    assert resumo["ultimas"] or resumo["no_ar"]


def test_demonstracao_fica_quieta_depois_da_parada_simulada(contexto):
    from hamstation.modules.mmdvm.servicos import ControleSimulado

    contexto.controle_hotspot = ControleSimulado(ativo=False)
    agora = [T]
    modulo = MmdvmModule(demo=True, relogio=lambda: agora[0], rng=random.Random(3))  # noqa: S311
    modulo.registrar_fonte(contexto)
    for _ in range(120):
        modulo.passo(contexto)
        agora[0] += timedelta(seconds=1)
    resumo = modulo.resumo(agora[0])
    assert resumo["ultimas"] == [] and resumo["no_ar"] == {}


def test_estado_chega_pelo_websocket_em_demonstracao(tmp_path):
    settings = Settings(data_dir=tmp_path, log_dir=tmp_path / "logs", demo=True)
    app = create_app(settings, modulos=[MmdvmModule(demo=True, intervalo_s=0.05)])
    with TestClient(app) as cliente, cliente.websocket_connect("/ws?topicos=mmdvm.*") as ws:
        mensagem = ws.receive_json()
        while mensagem.get("topico") != "mmdvm.estado":
            mensagem = ws.receive_json()
        assert mensagem["natureza"] == "simulado"
        assert mensagem["dados"]["leitura"] == "demonstracao"


def test_executar_publica_e_para(tmp_path, contexto):
    modulo = _modulo_lendo(tmp_path, T)
    modulo.intervalo_s = 0.01
    assinatura = contexto.barramento.assinar(["mmdvm.*"])

    async def rodar():
        tarefa = asyncio.create_task(modulo.executar(contexto))
        await asyncio.sleep(0.05)
        tarefa.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await tarefa

    asyncio.run(rodar())
    mensagens = []
    while not assinatura.fila.empty():
        mensagens.append(assinatura.fila.get_nowait())
    estado = next(m for m in mensagens if m.topico == "mmdvm.estado")
    assert estado.fonte == "MMDVMHost"
    # Sem controle de serviços no contexto, o estado dos serviços diz que está indisponível.
    servicos = next(m for m in mensagens if m.topico == "mmdvm.servicos")
    assert servicos.dados["disponivel"] is False
    assert servicos.dados["tx"]["liberado"] is False
