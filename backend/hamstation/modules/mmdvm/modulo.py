# SPDX-License-Identifier: GPL-3.0-or-later
"""Módulo "mmdvm": painel do hotspot a partir do MMDVMHost (Fase 6, entrega 6a).

Só leitura. A cada segundo lê as linhas novas do log do MMDVMHost e o resumo
do arquivo de configuração, monta o estado dos canais (os dois slots do DMR e
os demais modos) e publica no tópico ``mmdvm.estado``. Nada aqui muda a
configuração nem mexe na transmissão do hotspot: isso só chega com as
salvaguardas da seção 16 (entregas 6b e 6c).

Sem MMDVMHost no computador (o caso do PC de desenvolvimento), o módulo fica
aguardando e diz por quê. No modo DEMONSTRAÇÃO usa um hotspot simulado.
"""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import structlog

from hamstation.core.alertas import Nivel
from hamstation.core.eventos import Mensagem, Natureza
from hamstation.core.fontes import Fonte
from hamstation.modules.base import Contexto, StationModule
from hamstation.modules.mmdvm import ini, linhas
from hamstation.modules.mmdvm.demo import CONFIGURACAO_DEMO, Simulador
from hamstation.modules.mmdvm.leitor import LeitorLog
from hamstation.modules.mmdvm.painel import Painel
from hamstation.modules.mmdvm.servicos import PRINCIPAL, ErroServico
from hamstation.modules.mmdvm.transmissao import divergencia
from hamstation.modules.mmdvm.transmissao import estado as estado_transmissao

log = structlog.get_logger("hamstation.mmdvm")

ID_FONTE = "mmdvm.log"
TOPICO = "mmdvm.estado"
TOPICO_SERVICOS = "mmdvm.servicos"
SERVICOS_A_CADA_S = 5.0
#: Pastas de log de costume, quando o arquivo de configuração não diz.
PASTAS_LOG_PADRAO = (Path("/var/log/pi-star"), Path("/var/log/mmdvm"), Path("/var/log/MMDVM"))
PUBLICAR_SEMPRE_S = 30.0
SUCESSO_A_CADA_S = 60.0

TEXTOS = {
    "iniciando": "Iniciando",
    "demonstracao": "Hotspot simulado (modo demonstração)",
    "lendo": "Lendo o log do MMDVMHost",
    "sem_log": "O MMDVMHost ainda não escreveu o log de hoje",
    "sem_mmdvmhost": "MMDVMHost não encontrado neste computador",
}


class MmdvmModule(StationModule):
    nome = "mmdvm"
    descricao = "Hotspot MMDVM: estado, slots e qualidade, lidos do MMDVMHost (só leitura)"

    def __init__(
        self,
        arquivo_ini: Path | None = None,
        pasta_log: Path | None = None,
        prefixo_log: str | None = None,
        demo: bool = False,
        relogio: Callable[[], datetime] = lambda: datetime.now(UTC),
        intervalo_s: float = 1.0,
        rng: random.Random | None = None,
    ) -> None:
        self.arquivo_ini = arquivo_ini
        self.pasta_log = pasta_log
        self.prefixo_log = prefixo_log
        self.demo = demo
        self.relogio = relogio
        self.intervalo_s = intervalo_s
        self.rng = rng
        self.painel: Painel | None = None
        self.simulador: Simulador | None = None
        self.leitor: LeitorLog | None = None
        self.config: dict[str, Any] | None = None
        self.erro_config: str | None = None
        self.estado = "iniciando"
        self._ini_lido: tuple[Path, float] | None = None
        self._ultimo_sucesso = 0.0
        self._ultima_publicacao = 0.0

    # Configuração e log ------------------------------------------------------

    def atualizar_config(self) -> None:
        caminho = ini.encontrar(self.arquivo_ini)
        if caminho is None:
            self.config, self._ini_lido, self.erro_config = None, None, None
            return
        try:
            chave = (caminho, caminho.stat().st_mtime)
        except OSError:
            return
        if chave == self._ini_lido:
            return
        self._ini_lido = chave
        try:
            self.config, self.erro_config = ini.ler(caminho), None
        except (OSError, ValueError) as erro:
            self.config, self.erro_config = None, str(erro)
            log.warning("mmdvm_configuracao_invalida", arquivo=str(caminho), erro=str(erro))

    def _destino_log(self) -> tuple[Path, str, bool] | None:
        do_ini = (self.config or {}).get("log") or {}
        prefixo = self.prefixo_log or do_ini.get("prefixo") or "MMDVM"
        rotacao = do_ini.get("rotacao", True)
        if self.pasta_log is not None:
            return (self.pasta_log, prefixo, rotacao) if self.pasta_log.is_dir() else None
        candidatas = [Path(do_ini["pasta"])] if do_ini.get("pasta") else []
        candidatas += list(PASTAS_LOG_PADRAO)
        pasta = next((p for p in candidatas if p.is_dir()), None)
        return None if pasta is None else (pasta, prefixo, rotacao)

    def atualizar_leitor(self) -> None:
        destino = self._destino_log()
        if destino is None:
            self.leitor = None
            return
        pasta, prefixo, rotacao = destino
        if self.leitor and (self.leitor.pasta, self.leitor.prefixo, self.leitor.rotacao) == destino:
            return
        self.leitor = LeitorLog(pasta, prefixo, rotacao, self.relogio)
        log.info("mmdvm_lendo_log", pasta=str(pasta), prefixo=prefixo)

    def novas_linhas(self, contexto: Contexto, agora: datetime) -> list[str]:
        if self.demo:
            if self.simulador is None:
                # Sem cadastro, a demonstração usa um indicativo fictício (prefixo Q).
                self.simulador = Simulador(contexto.estacao.indicativo or "Q0HUB", self.rng)
                self.config = {
                    **CONFIGURACAO_DEMO,
                    "indicativo": contexto.estacao.indicativo,
                    "dmr_id": contexto.estacao.dmr_id,
                }
            self._mudar_estado(contexto, "demonstracao")
            linhas = self.simulador.linhas(agora)
            # Parado pela parada rápida simulada: o hotspot de mentira também fica quieto.
            controle = contexto.controle_hotspot
            return linhas if getattr(controle, "ativo", True) else []
        self.atualizar_config()
        self.atualizar_leitor()
        if self.leitor is None:
            self._mudar_estado(contexto, "sem_mmdvmhost")
            return []
        if not self.leitor.existe():
            self._mudar_estado(contexto, "sem_log")
            return []
        try:
            novas = self.leitor.ler_novas()
        except OSError as erro:
            contexto.fontes.falha(ID_FONTE, f"não foi possível ler o log: {erro}")
            return []
        self._mudar_estado(contexto, "lendo")
        if novas and time.monotonic() - self._ultimo_sucesso > SUCESSO_A_CADA_S:
            self._ultimo_sucesso = time.monotonic()
            contexto.fontes.sucesso(ID_FONTE)
        return novas

    def _mudar_estado(self, contexto: Contexto, estado: str) -> None:
        if estado == self.estado:
            return
        self.estado = estado
        if estado in ("lendo", "demonstracao"):
            self._ultimo_sucesso = time.monotonic()
            contexto.fontes.sucesso(ID_FONTE)
        else:
            contexto.fontes.falha(ID_FONTE, TEXTOS[estado])

    # Publicação --------------------------------------------------------------

    def resumo(self, agora: datetime) -> dict[str, Any]:
        painel = self.painel or Painel(UTC)
        return {
            **painel.resumo(agora),
            "leitura": self.estado,
            "leitura_texto": TEXTOS[self.estado],
            "config": self.config,
            "erro_config": self.erro_config,
            "arquivo_log": str(self.leitor.atual) if self.leitor and self.leitor.atual else None,
            "atualizado_em": agora.isoformat(),
            "fonte": "demonstração" if self.demo else "log do MMDVMHost",
        }

    def passo(self, contexto: Contexto) -> bool:
        """Lê o que chegou e atualiza o painel; devolve ``True`` se é hora de publicar."""
        agora = self.relogio()
        if self.painel is None:
            self.painel = Painel(ZoneInfo(contexto.estacao.fuso_horario))
        estado_antes = self.estado
        config_antes = self.config
        mudou = False
        for texto in self.novas_linhas(contexto, agora):
            evento = linhas.ler(texto)
            if evento is not None:
                mudou = self.painel.aplicar(evento) or mudou
        mudou = self.painel.expirar(agora) or mudou
        return mudou or self.estado != estado_antes or self.config is not config_antes

    def publicar(self, contexto: Contexto) -> None:
        self._ultima_publicacao = time.monotonic()
        contexto.barramento.publicar(
            Mensagem(
                topico=TOPICO,
                fonte="demonstração" if self.demo else "MMDVMHost",
                natureza=Natureza.SIMULADO if self.demo else Natureza.MEDIDO,
                dados=self.resumo(self.relogio()),
            )
        )

    def registrar_fonte(self, contexto: Contexto) -> None:
        contexto.fontes.registrar(
            Fonte(
                id=ID_FONTE,
                nome="MMDVMHost (log)",
                modulo=self.nome,
                descricao="Transmissões, slots e qualidade lidos do log do MMDVMHost",
                endereco=None if self.demo else str(self.pasta_log or "detecção automática"),
                intervalo_s=None,
            )
        )

    async def verificar_servicos(self, contexto: Contexto) -> dict[str, Any]:
        """Estado dos serviços e da liberação do TX; avisa se o hotspot roda bloqueado."""
        controle = contexto.controle_hotspot
        servicos: list[dict[str, Any]] = []
        motivo = None
        if controle is None:
            motivo = "controle dos serviços indisponível"
        else:
            motivo = controle.motivo
            try:
                servicos = [s.como_dict() for s in await controle.estados()]
            except ErroServico as erro:
                motivo = str(erro)
        tx = estado_transmissao(contexto.settings.data_dir)
        principal = next((s for s in servicos if s["nome"] == PRINCIPAL), None)
        rodando = bool(principal and principal["ativo"])
        # Seção 16.1: o MMDVMHost não deveria estar no ar sem a liberação do TX.
        contexto.alertas.condicao(
            "mmdvm.rodando_bloqueado",
            rodando and not tx["liberado"],
            categoria="tx",
            nivel=Nivel.PERIGO,
            titulo="Hotspot no ar com o TX bloqueado",
            mensagem="O MMDVMHost está rodando, mas o TX não foi liberado no HamStation Hub "
            f"({tx['motivo']}). Use a parada rápida ou configure a transmissão.",
            titulo_normal="Hotspot de acordo com a liberação do TX",
        )
        # O MMDVMHost no ar com frequências diferentes das liberadas também é perigo.
        diferenca = (
            divergencia(tx["configuracao"], self.config) if rodando and tx["liberado"] else None
        )
        contexto.alertas.condicao(
            "mmdvm.frequencia_diferente",
            diferenca is not None,
            categoria="tx",
            nivel=Nivel.PERIGO,
            titulo="Hotspot fora das frequências liberadas",
            mensagem=f"O arquivo do MMDVMHost está com {diferenca}. Use a parada rápida e "
            "acerte a configuração.",
            titulo_normal="Hotspot nas frequências liberadas",
        )
        dados = {
            "disponivel": bool(controle and controle.disponivel),
            "motivo": motivo,
            "servicos": servicos,
            "hotspot_rodando": rodando,
            "tx": {"liberado": tx["liberado"], "motivo": tx["motivo"]},
            "divergencia": diferenca,
        }
        contexto.barramento.publicar(
            Mensagem(
                topico=TOPICO_SERVICOS,
                fonte="demonstração" if self.demo else "systemd",
                natureza=Natureza.SIMULADO if self.demo else Natureza.MEDIDO,
                dados=dados,
            )
        )
        return dados

    async def executar(self, contexto: Contexto) -> None:
        self.registrar_fonte(contexto)
        primeira = True
        ultima_verificacao = 0.0
        while True:
            if time.monotonic() - ultima_verificacao > SERVICOS_A_CADA_S:
                ultima_verificacao = time.monotonic()
                try:
                    await self.verificar_servicos(contexto)
                except (OSError, ValueError) as erro:
                    log.warning("mmdvm_servicos_falhou", erro=str(erro))
            if (
                self.passo(contexto)
                or primeira
                or (time.monotonic() - self._ultima_publicacao > PUBLICAR_SEMPRE_S)
            ):
                self.publicar(contexto)
                primeira = False
            await asyncio.sleep(self.intervalo_s)
