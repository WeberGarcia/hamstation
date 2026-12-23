# SPDX-License-Identifier: GPL-3.0-or-later
"""Salvaguardas de transmissão do hotspot (seção 16; Fase 6, entregas 6b a 6d).

Testes obrigatórios da seção 16.5, com o adaptador simulado do MMDVM:
TX desligado até a configuração, recusa fora da faixa, recusa sem
autenticação, parada rápida e gravação da auditoria. E também: rede local,
CSRF, perfis, confirmação em duas etapas e o aviso de hotspot no ar com o TX
bloqueado.
"""

import asyncio
import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from hamstation.core import faixas
from hamstation.core.acesso import Acesso, ErroAcesso, hash_senha, verificar_senha
from hamstation.main import create_app
from hamstation.modules.mmdvm import MmdvmModule
from hamstation.modules.mmdvm.servicos import ControleSimulado
from hamstation.modules.mmdvm.transmissao import NOME_ARQUIVO, VERSAO_INTEGRACAO

ESTACAO = ("127.0.0.1", 50000)  # o navegador da tela da própria estação
LAN = ("192.168.0.20", 50000)  # um PC na rede local
INTERNET = ("203.0.113.9", 50000)  # endereço de documentação, fora da rede local
SENHA = "senha-boa-123"
PEDIDO = {
    "indicativo": "PY2TESTE",
    "classe": "A",
    "rx_hz": 434_200_000,
    "tx_hz": 439_200_000,
    "responsavel": True,
}


@pytest.fixture
def app(settings):
    app = create_app(settings, modulos=[])
    app.state.controle_hotspot = ControleSimulado(ativo=True)
    return app


def _cliente(app, origem=LAN) -> TestClient:
    return TestClient(app, client=origem)


def _admin(app, origem=LAN) -> tuple[TestClient, dict[str, str]]:
    """Cria o administrador na tela da estação e entra a partir de ``origem``."""
    with TestClient(app, client=ESTACAO) as local:
        if not local.get("/api/v1/acesso/estado").json()["existe_administrador"]:
            r = local.post(
                "/api/v1/acesso/primeiro-administrador", json={"nome": "joana", "senha": SENHA}
            )
            assert r.status_code == 200, r.text
    cliente = _cliente(app, origem)
    r = cliente.post("/api/v1/acesso/entrar", json={"nome": "joana", "senha": SENHA})
    assert r.status_code == 200, r.text
    return cliente, {"X-CSRF-Token": r.json()["csrf"]}


def _auditoria(app) -> list[dict]:
    return app.state.auditoria.listar()


def _validar_faixas(cliente, csrf):
    r = cliente.post("/api/v1/hotspot/faixas/validar", headers=csrf)
    assert r.status_code == 200, r.text


def _liberar(cliente, csrf, pedido=PEDIDO):
    r = cliente.post("/api/v1/hotspot/transmissao/preparar", json=pedido, headers=csrf)
    assert r.status_code == 200, r.text
    r = cliente.post(
        "/api/v1/hotspot/transmissao/confirmar", json={"codigo": r.json()["codigo"]}, headers=csrf
    )
    assert r.status_code == 200, r.text
    return r.json()


# Senhas e sessões -------------------------------------------------------------


def test_senha_guardada_so_como_hash_scrypt():
    guardado = hash_senha(SENHA)
    assert guardado.startswith("scrypt$") and SENHA not in guardado
    assert verificar_senha(SENHA, guardado)
    assert not verificar_senha("outra-senha-123", guardado)
    assert hash_senha(SENHA) != guardado  # sal aleatório


def test_regras_de_usuario(contexto):
    acesso = Acesso(contexto.sessoes)
    with pytest.raises(ErroAcesso, match="pelo menos 10"):
        acesso.criar_usuario("joana", "curta", "administrador")
    with pytest.raises(ErroAcesso, match="perfil"):
        acesso.criar_usuario("joana", SENHA, "root")
    acesso.criar_usuario("joana", SENHA, "administrador")
    with pytest.raises(ErroAcesso, match="único administrador"):
        acesso.desativar("joana")


def test_sessao_expira_por_inatividade(contexto):
    agora = [datetime(2026, 12, 21, 12, tzinfo=UTC)]
    acesso = Acesso(contexto.sessoes, relogio=lambda: agora[0])
    acesso.criar_usuario("joana", SENHA, "administrador")
    nova = acesso.entrar("joana", SENHA, "192.168.0.20")
    assert acesso.sessao(nova.token).perfil == "administrador"
    agora[0] += timedelta(hours=3)
    assert acesso.sessao(nova.token) is None


def test_bloqueio_apos_tentativas_erradas(contexto):
    acesso = Acesso(contexto.sessoes)
    acesso.criar_usuario("joana", SENHA, "administrador")
    for _ in range(5):
        with pytest.raises(ErroAcesso, match="incorretos"):
            acesso.entrar("joana", "errada-errada", "192.168.0.20")
    with pytest.raises(ErroAcesso, match="muitas tentativas"):
        acesso.entrar("joana", SENHA, "192.168.0.20")
    # Outro endereço não é afetado.
    assert acesso.entrar("joana", SENHA, "192.168.0.21").sessao.usuario == "joana"


def test_rede_local_e_ipv4_dentro_de_ipv6(contexto):
    acesso = Acesso(contexto.sessoes)
    assert acesso.eh_local("192.168.1.10") and acesso.eh_local("::ffff:10.0.0.5")
    assert not acesso.eh_local("203.0.113.9") and not acesso.eh_local("testclient")


def test_primeiro_administrador_so_na_propria_estacao(app):
    with _cliente(app, LAN) as cliente:
        r = cliente.post(
            "/api/v1/acesso/primeiro-administrador", json={"nome": "intruso", "senha": SENHA}
        )
        assert r.status_code == 403
    assert _auditoria(app)[0]["acao"] == "criar_administrador"
    assert _auditoria(app)[0]["resultado"] == "recusado"
    _admin(app)
    with _cliente(app, ESTACAO) as cliente:
        r = cliente.post(
            "/api/v1/acesso/primeiro-administrador", json={"nome": "outro", "senha": SENHA}
        )
        assert r.status_code == 409


def test_login_so_da_rede_local(app):
    _admin(app)
    with _cliente(app, INTERNET) as cliente:
        r = cliente.post("/api/v1/acesso/entrar", json={"nome": "joana", "senha": SENHA})
        assert r.status_code == 403


def test_senha_nunca_vai_para_a_auditoria(app):
    _admin(app)
    with _cliente(app) as cliente:
        cliente.post("/api/v1/acesso/entrar", json={"nome": "joana", "senha": "senha-errada-1"})
    texto = json.dumps(_auditoria(app))
    assert SENHA not in texto and "senha-errada-1" not in texto


# Seção 16.5: TX desligado até a configuração ---------------------------------


def test_tx_comeca_bloqueado_e_iniciar_e_recusado(app):
    cliente, csrf = _admin(app)
    estado = cliente.get("/api/v1/hotspot/transmissao").json()
    assert estado["liberado"] is False
    assert "ainda não configurou" in estado["motivo"]
    r = cliente.post("/api/v1/hotspot/iniciar", json={"confirmo": True}, headers=csrf)
    assert r.status_code == 409 and "TX bloqueado" in r.json()["detail"]
    assert app.state.controle_hotspot.comandos == []
    assert _auditoria(app)[0]["acao"] == "iniciar_hotspot"
    assert _auditoria(app)[0]["resultado"] == "recusado"


def test_sem_validar_a_tabela_de_faixas_nada_e_aceito(app):
    cliente, csrf = _admin(app)
    r = cliente.post("/api/v1/hotspot/transmissao/preparar", json=PEDIDO, headers=csrf)
    assert r.status_code == 422 and "não foi validada" in r.json()["detail"]


def test_liberar_em_duas_etapas_e_iniciar(app):
    cliente, csrf = _admin(app)
    _validar_faixas(cliente, csrf)
    r = cliente.post("/api/v1/hotspot/transmissao/preparar", json=PEDIDO, headers=csrf)
    assert r.status_code == 200
    preparo = r.json()
    assert {m["campo"] for m in preparo["mudancas"]} == {"indicativo", "classe", "rx_hz", "tx_hz"}
    # Preparar não muda nada.
    assert cliente.get("/api/v1/hotspot/transmissao").json()["liberado"] is False
    r = cliente.post(
        "/api/v1/hotspot/transmissao/confirmar", json={"codigo": preparo["codigo"]}, headers=csrf
    )
    assert r.status_code == 200 and r.json()["liberado"] is True
    # O código é de uso único.
    r = cliente.post(
        "/api/v1/hotspot/transmissao/confirmar", json={"codigo": preparo["codigo"]}, headers=csrf
    )
    assert r.status_code == 422
    app.state.controle_hotspot.ativo = False
    r = cliente.post("/api/v1/hotspot/iniciar", json={"confirmo": False}, headers=csrf)
    assert r.status_code == 409 and "confirme" in r.json()["detail"]
    r = cliente.post("/api/v1/hotspot/iniciar", json={"confirmo": True}, headers=csrf)
    assert r.status_code == 200
    assert app.state.controle_hotspot.comandos == ["iniciar"]
    acoes = [(a["acao"], a["resultado"]) for a in _auditoria(app)]
    assert ("liberar_transmissao", "ok") in acoes and ("iniciar_hotspot", "ok") in acoes
    liberacao = next(
        a for a in _auditoria(app) if (a["acao"], a["resultado"]) == ("liberar_transmissao", "ok")
    )
    assert liberacao["detalhes"]["tx_hz"] == 439_200_000 and liberacao["usuario"] == "joana"
    assert liberacao["origem"] == "192.168.0.20"


def test_atualizacao_da_integracao_bloqueia_o_tx_de_novo(app, settings):
    cliente, csrf = _admin(app)
    _validar_faixas(cliente, csrf)
    _liberar(cliente, csrf)
    arquivo = settings.data_dir / NOME_ARQUIVO
    dados = json.loads(arquivo.read_text())
    dados["versao_integracao"] = VERSAO_INTEGRACAO - 1
    arquivo.write_text(json.dumps(dados))
    estado = cliente.get("/api/v1/hotspot/transmissao").json()
    assert estado["liberado"] is False and "atualizada" in estado["motivo"]


def test_backup_restaurado_bloqueia_o_tx(app, settings):
    cliente, csrf = _admin(app)
    _validar_faixas(cliente, csrf)
    _liberar(cliente, csrf)
    arquivo = settings.data_dir / NOME_ARQUIVO
    arquivo.write_text(json.dumps({**json.loads(arquivo.read_text()), "restaurado": True}))
    assert cliente.get("/api/v1/hotspot/transmissao").json()["liberado"] is False


def test_nova_versao_da_tabela_de_faixas_pede_nova_validacao(app, settings):
    cliente, csrf = _admin(app)
    _validar_faixas(cliente, csrf)
    _liberar(cliente, csrf)
    tabela = faixas.carregar_tabela(settings.data_dir)
    tabela["versao"] = "2027-01-01"
    tabela.pop("origem")
    (settings.data_dir / faixas.NOME_TABELA).write_text(json.dumps(tabela))
    estado = cliente.get("/api/v1/hotspot/transmissao").json()
    assert estado["liberado"] is False and "tabela de faixas" in estado["motivo"]


# Seção 16.5 e ADR 0007: só canal do plano da Anatel ------------------------------


@pytest.mark.parametrize(
    ("rx_hz", "tx_hz", "trecho"),
    [
        # Fora do plano de repetidora (TX fora do par de +5 MHz).
        (434_200_000, 446_006_250, "não é par de canais de repetidora"),
        # Os dados de exemplo antigos: 433,8/438,8 não é par do plano.
        (433_800_000, 438_800_000, "não é par de canais de repetidora"),
        # Simplex fora dos canais de IVG.
        (433_500_000, 433_500_000, "não é canal de IVG"),
        (150_000_000, 150_000_000, "não é canal de IVG"),
        # Subfaixa exclusiva de satélites: recusada, não só avisada.
        (436_000_000, 436_000_000, "satélites"),
        (434_200_000, 436_000_000, "satélites"),
    ],
)
def test_fora_do_plano_de_canais_e_recusado_e_auditado(app, rx_hz, tx_hz, trecho):
    cliente, csrf = _admin(app)
    _validar_faixas(cliente, csrf)
    r = cliente.post(
        "/api/v1/hotspot/transmissao/preparar",
        json={**PEDIDO, "rx_hz": rx_hz, "tx_hz": tx_hz},
        headers=csrf,
    )
    assert r.status_code == 422 and trecho in r.json()["detail"]
    ultima = _auditoria(app)[0]
    assert (ultima["acao"], ultima["resultado"]) == ("preparar_transmissao", "recusado")
    assert ultima["detalhes"]["tx_hz"] == tx_hz and trecho in ultima["motivo"]


def test_recusa_aponta_o_canal_mais_proximo(settings):
    tabela = faixas.carregar_tabela(settings.data_dir)
    v = faixas.verificar(tabela, "C", 433_070_000, 433_070_000)
    assert not v.aceita and "o mais próximo é 433,0650 MHz" in v.motivo


@pytest.mark.parametrize(
    ("rx_hz", "tx_hz", "nome"),
    [
        # IVG (Tabela LIII): primeiro e último canal de cada faixa.
        (145_015_000, 145_015_000, "2 m, canal 1 de IVG"),
        (145_195_000, 145_195_000, "2 m, canal 13 de IVG"),
        (223_745_000, 223_745_000, "1,3 m, canal 3 de IVG"),
        (433_065_000, 433_065_000, "70 cm, canal 1 de IVG"),
        (433_140_000, 433_140_000, "70 cm, canal 6 de IVG"),
        # Repetidora (Tabela LII): RX em Fn, TX em Fn + ED.
        (434_025_000, 439_025_000, "70 cm, canal 1 de repetidora"),
        (434_975_000, 439_975_000, "70 cm, canal 39 de repetidora"),
        (144_610_000, 145_210_000, "2 m, canal 1 de repetidora (plano 144,61)"),
        (146_370_000, 146_970_000, "2 m, canal 19 de repetidora (plano 146,01)"),
        (222_260_000, 223_860_000, "1,3 m, canal 1 de repetidora"),
        # Nota 18: no plano de 147,0 MHz, Fn é a transmissão e o RX fica 600 kHz acima.
        (147_600_000, 147_000_000, "2 m, canal 1 de repetidora (plano 147,0)"),
        (147_990_000, 147_390_000, "2 m, canal 14 de repetidora (plano 147,0)"),
    ],
)
def test_canais_do_ato_926_sao_aceitos_para_todas_as_classes(settings, rx_hz, tx_hz, nome):
    tabela = faixas.carregar_tabela(settings.data_dir)
    for classe in ("A", "B", "C"):
        v = faixas.verificar(tabela, classe, rx_hz, tx_hz)
        assert v.aceita and v.canal is not None and v.canal.nome.startswith(nome), v.motivo


@pytest.mark.parametrize(
    ("rx_hz", "tx_hz"),
    [
        (145_210_000, 145_210_000),  # entre canais de IVG
        (433_155_000, 433_155_000),  # depois do último canal de IVG em 70 cm
        (435_000_000, 440_000_000),  # depois do último canal de repetidora
        (439_025_000, 434_025_000),  # par invertido
        (147_000_000, 147_600_000),  # Nota 18 ao contrário
    ],
)
def test_fora_dos_limites_do_plano_e_recusado(settings, rx_hz, tx_hz):
    tabela = faixas.carregar_tabela(settings.data_dir)
    assert not faixas.verificar(tabela, "A", rx_hz, tx_hz).aceita


def test_nenhum_canal_cai_na_subfaixa_de_satelites(settings):
    tabela = faixas.carregar_tabela(settings.data_dir)
    lista = faixas.canais(tabela)
    assert len(lista) == 13 + 3 + 6 + 15 + 19 + 14 + 29 + 39
    for c in lista:
        for r in tabela["recusar"]:
            assert not r["inicio_hz"] <= c.rx_hz <= r["fim_hz"]
            assert not r["inicio_hz"] <= c.tx_hz <= r["fim_hz"]


def test_tabela_sem_a_classe_recusa(settings):
    tabela = faixas.carregar_tabela(settings.data_dir)
    tabela["classes"] = ["A", "B"]
    v = faixas.verificar(tabela, "C", 145_015_000, 145_015_000)
    assert not v.aceita and "classe C" in v.motivo


def test_tabela_no_formato_antigo_e_recusada(settings):
    antiga = {"versao": "2026-12-01", "faixas": [{"nome": "2 m"}]}
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    (settings.data_dir / faixas.NOME_TABELA).write_text(json.dumps(antiga))
    with pytest.raises(ValueError, match="ADR 0007"):
        faixas.carregar_tabela(settings.data_dir)


def test_tabela_traz_versao_e_fonte(settings):
    tabela = faixas.carregar_tabela(settings.data_dir)
    assert tabela["versao"]
    assert any("926/2024" in r for r in tabela["referencias"])
    assert all("926/2024" in p["fonte"] for p in tabela["simplex"] + tabela["duplex"])


def test_duplex_avisa_das_regras_de_repetidora(app):
    cliente, csrf = _admin(app)
    _validar_faixas(cliente, csrf)
    r = cliente.post("/api/v1/hotspot/transmissao/preparar", json=PEDIDO, headers=csrf)
    assert r.status_code == 200
    assert r.json()["canal"]["modo"] == "duplex"
    assert any("3448/2026" in a for a in r.json()["avisos"])
    simplex = {**PEDIDO, "rx_hz": 433_065_000, "tx_hz": 433_065_000}
    r = cliente.post("/api/v1/hotspot/transmissao/preparar", json=simplex, headers=csrf)
    assert r.status_code == 200 and r.json()["avisos"] == []


def test_estado_traz_a_lista_de_canais(app):
    with TestClient(app, client=ESTACAO) as cliente:
        canais = cliente.get("/api/v1/hotspot/transmissao").json()["faixas"]["canais"]
    primeiro_ivg_70cm = canais[13 + 3]
    assert (primeiro_ivg_70cm["modo"], primeiro_ivg_70cm["faixa"]) == ("simplex", "70 cm")
    assert primeiro_ivg_70cm["rx_hz"] == primeiro_ivg_70cm["tx_hz"] == 433_065_000
    assert all("Ato 926/2024" in c["fonte"] for c in canais)


def test_sem_confirmar_responsabilidade_e_recusado(app):
    cliente, csrf = _admin(app)
    _validar_faixas(cliente, csrf)
    r = cliente.post(
        "/api/v1/hotspot/transmissao/preparar", json={**PEDIDO, "responsavel": False}, headers=csrf
    )
    assert r.status_code == 422 and "responsável" in r.json()["detail"]


# Seção 16.5: recusa sem autenticação ------------------------------------------


def test_sem_login_tudo_que_afeta_o_tx_e_recusado_e_auditado(app):
    _admin(app)
    with _cliente(app, LAN) as visitante:
        for rota, corpo in (
            ("/api/v1/hotspot/transmissao/preparar", PEDIDO),
            ("/api/v1/hotspot/transmissao/confirmar", {"codigo": "x" * 20}),
            ("/api/v1/hotspot/iniciar", {"confirmo": True}),
            ("/api/v1/hotspot/faixas/validar", None),
            ("/api/v1/hotspot/transmissao/bloquear", None),
        ):
            r = visitante.post(rota, json=corpo)
            assert r.status_code == 401, rota
    recusas = [a for a in _auditoria(app) if a["resultado"] == "recusado"]
    assert {a["acao"] for a in recusas} >= {
        "preparar_transmissao",
        "liberar_transmissao",
        "iniciar_hotspot",
        "validar_faixas",
        "bloquear_transmissao",
    }


def test_operador_nao_configura_a_transmissao(app):
    admin, csrf = _admin(app)
    admin.post(
        "/api/v1/acesso/usuarios",
        headers=csrf,
        json={"nome": "operador1", "senha": SENHA, "perfil": "operador"},
    )
    operador = _cliente(app)
    r = operador.post("/api/v1/acesso/entrar", json={"nome": "operador1", "senha": SENHA})
    csrf_op = {"X-CSRF-Token": r.json()["csrf"]}
    r = operador.post("/api/v1/hotspot/transmissao/preparar", json=PEDIDO, headers=csrf_op)
    assert r.status_code == 403 and "administrador" in r.json()["detail"]
    # O operador lê a auditoria.
    assert operador.get("/api/v1/acesso/auditoria").status_code == 200


def test_sem_csrf_e_recusado(app):
    cliente, _csrf = _admin(app)
    r = cliente.post("/api/v1/hotspot/faixas/validar")
    assert r.status_code == 403 and "CSRF" in r.json()["detail"]


def test_da_internet_e_recusado_mesmo_com_sessao(app):
    cliente, csrf = _admin(app)
    # Mesma sessão (cookie), mas o pedido chega de fora da rede local.
    de_fora = TestClient(app, client=INTERNET, cookies=cliente.cookies)
    r = de_fora.post("/api/v1/hotspot/faixas/validar", headers=csrf)
    assert r.status_code == 403 and "rede local" in r.json()["detail"]


# Seção 16.5: parada rápida ----------------------------------------------------


def test_parada_rapida_na_tela_da_estacao_sem_login(app):
    with _cliente(app, ESTACAO) as cliente:
        r = cliente.post("/api/v1/hotspot/parar", headers={"X-Parada-Rapida": "1"})
    assert r.status_code == 200
    assert app.state.controle_hotspot.comandos == ["parar"]
    assert app.state.controle_hotspot.ativo is False
    ultima = _auditoria(app)[0]
    assert (ultima["acao"], ultima["resultado"], ultima["origem"]) == (
        "parada_rapida",
        "ok",
        "127.0.0.1",
    )


def test_parada_rapida_sem_o_cabecalho_nao_vale_sem_login(app):
    # Um site de fora não consegue mandar o cabeçalho: sem ele, a regra é a da rede.
    with _cliente(app, ESTACAO) as cliente:
        assert cliente.post("/api/v1/hotspot/parar").status_code == 401
    assert app.state.controle_hotspot.comandos == []


def test_parada_rapida_pela_rede_exige_login(app):
    with _cliente(app, LAN) as visitante:
        r = visitante.post("/api/v1/hotspot/parar", headers={"X-Parada-Rapida": "1"})
        assert r.status_code == 401
    cliente, csrf = _admin(app)
    r = cliente.post("/api/v1/hotspot/parar", headers=csrf)
    assert r.status_code == 200 and app.state.controle_hotspot.comandos == ["parar"]


def test_falha_ao_parar_e_informada_e_auditada(app):
    app.state.controle_hotspot.falhar = True
    with _cliente(app, ESTACAO) as cliente:
        r = cliente.post("/api/v1/hotspot/parar", headers={"X-Parada-Rapida": "1"})
    assert r.status_code == 502
    assert _auditoria(app)[0]["resultado"] == "erro"


def test_bloquear_o_tx_e_sempre_possivel_para_o_administrador(app):
    cliente, csrf = _admin(app)
    _validar_faixas(cliente, csrf)
    _liberar(cliente, csrf)
    r = cliente.post("/api/v1/hotspot/transmissao/bloquear", headers=csrf)
    assert r.status_code == 200 and r.json()["liberado"] is False


# Seção 16.3: auditoria ---------------------------------------------------------


def test_auditoria_e_somente_de_insercao(app):
    from sqlalchemy import text

    _admin(app)
    with pytest.raises(Exception, match="somente de insercao"), app.state.engine.begin() as con:
        con.execute(text("DELETE FROM auditoria"))


def test_auditoria_nao_se_le_sem_login(app):
    _admin(app)
    with _cliente(app) as visitante:
        assert visitante.get("/api/v1/acesso/auditoria").status_code == 401


# Serviços e aviso de hotspot no ar com o TX bloqueado ---------------------------


def test_servicos_e_aviso_de_hotspot_rodando_bloqueado(contexto):
    contexto.controle_hotspot = ControleSimulado(ativo=True)
    modulo = MmdvmModule(demo=True)
    dados = asyncio.run(modulo.verificar_servicos(contexto))
    assert dados["hotspot_rodando"] is True and dados["tx"]["liberado"] is False
    alertas = contexto.alertas.listar()
    assert alertas[0].categoria == "tx" and "TX bloqueado" in alertas[0].titulo
    contexto.controle_hotspot.ativo = False
    asyncio.run(modulo.verificar_servicos(contexto))
    assert contexto.alertas.listar()[0].titulo == "Hotspot de acordo com a liberação do TX"


def test_servicos_pela_api(app):
    with _cliente(app) as cliente:
        dados = cliente.get("/api/v1/hotspot/servicos").json()
    assert dados["disponivel"] is True
    assert {s["nome"] for s in dados["servicos"]} >= {"mmdvmhost", "dmrgateway"}


def test_importar_configuracao_do_pi_star_sem_segredos(app, settings, tmp_path):
    from pathlib import Path

    origem = Path(__file__).parent / "dados" / "mmdvm" / "mmdvmhost"
    destino = tmp_path / "mmdvmhost"
    destino.write_text(origem.read_text())
    settings.mmdvm_ini = destino
    cliente, _csrf = _admin(app)
    r = cliente.get("/api/v1/hotspot/importar")
    assert r.status_code == 200
    dados = r.json()
    assert (dados["indicativo"], dados["rx_hz"], dados["tx_hz"]) == (
        "Q1ABC",
        434_200_000,
        439_200_000,
    )
    assert "segredo" not in json.dumps(dados)
    assert dados["modos"] and "sistema" in dados


def test_versao_do_pi_star(tmp_path):
    from hamstation.modules.mmdvm import ini

    arquivo = tmp_path / "pistar-release"
    assert ini.sistema(arquivo) is None
    arquivo.write_text("[Pi-Star]\nVersion = 4.1.6\nMMDVMHost = 20230106\n")
    assert ini.sistema(arquivo) == "Pi-Star 4.1.6"
    arquivo.write_text("lixo sem seção")
    assert ini.sistema(arquivo) is None


# Frequências do MMDVMHost diferentes das liberadas -------------------------------


def _liberar_direto(data_dir):
    from hamstation.core import faixas
    from hamstation.modules.mmdvm.transmissao import Pedido, Transmissao

    faixas.validar(data_dir, faixas.carregar_tabela(data_dir), "joana")
    transmissao = Transmissao(data_dir)
    preparo = transmissao.preparar(Pedido(**PEDIDO), "joana")
    transmissao.confirmar(preparo["codigo"], "joana")


def test_divergencia_entre_liberado_e_arquivo():
    from hamstation.modules.mmdvm.transmissao import divergencia

    liberado = {"rx_hz": 434_200_000, "tx_hz": 439_200_000}
    assert divergencia(liberado, {"rx_hz": 434_200_000, "tx_hz": 439_200_000}) is None
    assert divergencia(None, {"rx_hz": 1}) is None
    assert divergencia(liberado, None) is None
    texto = divergencia(liberado, {"rx_hz": 434_200_000, "tx_hz": 439_225_000})
    assert texto == "TX 439,2250 MHz (liberado 439,2000 MHz)"


def test_aviso_de_hotspot_fora_das_frequencias_liberadas(contexto):
    _liberar_direto(contexto.settings.data_dir)
    contexto.controle_hotspot = ControleSimulado(ativo=True)
    modulo = MmdvmModule(demo=True)
    modulo.config = {"rx_hz": 434_200_000, "tx_hz": 439_200_000}
    dados = asyncio.run(modulo.verificar_servicos(contexto))
    assert dados["tx"]["liberado"] is True and dados["divergencia"] is None
    assert not any("fora das frequências" in a.titulo for a in contexto.alertas.listar())
    modulo.config = {"rx_hz": 434_200_000, "tx_hz": 439_225_000}
    dados = asyncio.run(modulo.verificar_servicos(contexto))
    assert "439,2250" in dados["divergencia"]
    alerta = contexto.alertas.listar()[0]
    assert alerta.categoria == "tx" and alerta.titulo == "Hotspot fora das frequências liberadas"


def test_iniciar_recusado_com_arquivo_do_mmdvmhost_diferente(app, settings, tmp_path):
    from pathlib import Path

    texto = (Path(__file__).parent / "dados" / "mmdvm" / "mmdvmhost").read_text()
    destino = tmp_path / "mmdvmhost"
    destino.write_text(texto.replace("439200000", "439225000"))
    settings.mmdvm_ini = destino
    app.state.controle_hotspot.ativo = False
    cliente, csrf = _admin(app)
    _validar_faixas(cliente, csrf)
    _liberar(cliente, csrf)
    r = cliente.post("/api/v1/hotspot/iniciar", json={"confirmo": True}, headers=csrf)
    assert r.status_code == 409 and "439,2250" in r.json()["detail"]
    assert app.state.controle_hotspot.comandos == []
    destino.write_text(texto)
    r = cliente.post("/api/v1/hotspot/iniciar", json={"confirmo": True}, headers=csrf)
    assert r.status_code == 200
    assert app.state.controle_hotspot.comandos == ["iniciar"]


def test_csrf_confere_em_tempo_constante():
    from types import SimpleNamespace

    from hamstation.api.acesso import csrf_confere

    sessao = SimpleNamespace(csrf="abc123")
    pedido = SimpleNamespace(headers={"X-CSRF-Token": "abc123"})
    assert csrf_confere(pedido, sessao) is True
    assert csrf_confere(SimpleNamespace(headers={"X-CSRF-Token": "abc124"}), sessao) is False
    assert csrf_confere(SimpleNamespace(headers={}), sessao) is False
