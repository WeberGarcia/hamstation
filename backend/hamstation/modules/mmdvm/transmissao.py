# SPDX-License-Identifier: GPL-3.0-or-later
"""Liberação da transmissão do hotspot (seção 16.1).

O hotspot começa com o TX **bloqueado**. Ele só fica liberado depois que um
administrador informa indicativo, classe da licença e um canal do plano da
Anatel (ADR 0007), e confirma que é o responsável pela estação.
Toda mudança passa por duas etapas: ``preparar`` mostra o que vai mudar e
devolve um código de confirmação de uso único, válido por 2 minutos;
``confirmar`` aplica. Recusas e aplicações vão para a auditoria (no chamador).

A liberação perde o valor (TX bloqueado de novo) quando:

* a integração com o MMDVM muda de versão (atualização do HamStation Hub);
* o arquivo é restaurado de um backup (``restaurado`` marcado na restauração);
* a validação da tabela de faixas deixa de valer (outra versão da tabela).

Este arquivo não liga nada: o MMDVMHost só é iniciado pelo painel quando a
liberação vale (entrega 6c), e nunca automaticamente.
"""

from __future__ import annotations

import json
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from hamstation.core import faixas
from hamstation.core.arquivos import gravar_atomico

NOME_ARQUIVO = "hotspot-transmissao.json"
#: Sobe quando uma atualização muda a forma de integrar com o MMDVM: o TX volta a bloquear.
VERSAO_INTEGRACAO = 1
VALIDADE_CONFIRMACAO = timedelta(minutes=2)


class Recusa(Exception):
    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo


@dataclass
class Pedido:
    indicativo: str
    classe: str
    rx_hz: int
    tx_hz: int
    responsavel: bool

    def como_dict(self) -> dict[str, Any]:
        return {
            "indicativo": self.indicativo,
            "classe": self.classe,
            "rx_hz": self.rx_hz,
            "tx_hz": self.tx_hz,
        }


@dataclass
class _Pendente:
    pedido: Pedido
    usuario: str
    expira: datetime


def ler(data_dir: Path) -> dict[str, Any] | None:
    caminho = data_dir / NOME_ARQUIVO
    if not caminho.is_file():
        return None
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def estado(data_dir: Path) -> dict[str, Any]:
    """Se o TX está liberado e, se não, por quê."""
    atual = ler(data_dir)
    tabela = faixas.carregar_tabela(data_dir)
    validada = faixas.validacao(data_dir, tabela)
    motivo = None
    if atual is None or not atual.get("liberado"):
        motivo = "o administrador ainda não configurou e liberou o TX do hotspot"
    elif atual.get("versao_integracao") != VERSAO_INTEGRACAO:
        motivo = "a integração com o MMDVM foi atualizada: confirme a configuração de novo"
    elif atual.get("restaurado"):
        motivo = "configuração restaurada de um backup: confirme de novo"
    elif validada is None or atual.get("versao_faixas") != tabela["versao"]:
        motivo = "a tabela de faixas mudou ou não foi validada: valide e confirme de novo"
    else:
        v = faixas.verificar(
            tabela, atual.get("classe"), int(atual.get("rx_hz") or 0), int(atual.get("tx_hz") or 0)
        )
        motivo = v.motivo
    return {
        "liberado": motivo is None,
        "motivo": motivo,
        "configuracao": atual,
        "faixas": {**faixas.resumo(tabela), "validacao": validada},
    }


class Transmissao:
    def __init__(
        self, data_dir: Path, relogio: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self.data_dir = data_dir
        self.relogio = relogio
        self._pendentes: dict[str, _Pendente] = {}

    def preparar(self, pedido: Pedido, usuario: str) -> dict[str, Any]:
        """Confere tudo e devolve o resumo da mudança com o código de confirmação."""
        if not pedido.responsavel:
            raise Recusa("é preciso confirmar que você é o responsável pela estação")
        indicativo = pedido.indicativo.strip().upper()
        if not (3 <= len(indicativo) <= 10 and indicativo.isalnum()):
            raise Recusa("indicativo inválido")
        pedido.indicativo = indicativo
        tabela = faixas.carregar_tabela(self.data_dir)
        if faixas.validacao(self.data_dir, tabela) is None:
            raise Recusa(
                "a tabela de faixas ainda não foi validada pelo operador com a regulamentação "
                "da Anatel"
            )
        v = faixas.verificar(tabela, pedido.classe, pedido.rx_hz, pedido.tx_hz)
        if not v.aceita or v.canal is None:
            raise Recusa(v.motivo or "canal fora do plano da Anatel")
        avisos = list(v.avisos)
        if v.canal.modo == "duplex":
            avisos.append(
                "duplex é estação repetidora: confira as regras do Ato 3448/2026, item 10.5, "
                "no quadro de regras de repetidora"
            )
        anterior = ler(self.data_dir) or {}
        mudancas = [
            {"campo": campo, "antes": anterior.get(campo), "depois": valor}
            for campo, valor in pedido.como_dict().items()
            if anterior.get(campo) != valor
        ]
        agora = self.relogio()
        self._pendentes = {c: p for c, p in self._pendentes.items() if p.expira > agora}
        codigo = secrets.token_urlsafe(16)
        self._pendentes[codigo] = _Pendente(pedido, usuario, agora + VALIDADE_CONFIRMACAO)
        return {
            "codigo": codigo,
            "expira_em": (agora + VALIDADE_CONFIRMACAO).isoformat(),
            "mudancas": mudancas,
            "avisos": avisos,
            "canal": v.canal.como_dict(),
            "pedido": pedido.como_dict(),
        }

    def confirmar(self, codigo: str, usuario: str) -> dict[str, Any]:
        agora = self.relogio()
        pendente = self._pendentes.pop(codigo, None)
        if pendente is None or pendente.expira <= agora:
            raise Recusa("confirmação inexistente ou vencida: prepare a mudança de novo")
        if pendente.usuario != usuario:
            raise Recusa("a confirmação precisa ser feita por quem preparou a mudança")
        tabela = faixas.carregar_tabela(self.data_dir)
        dados = {
            **pendente.pedido.como_dict(),
            "liberado": True,
            "responsavel": usuario,
            "confirmado_em": agora.isoformat(),
            "versao_integracao": VERSAO_INTEGRACAO,
            "versao_faixas": tabela["versao"],
        }
        gravar_atomico(
            self.data_dir / NOME_ARQUIVO, json.dumps(dados, ensure_ascii=False, indent=2)
        )
        return dados

    def bloquear(self, usuario: str) -> dict[str, Any]:
        """Bloqueia o TX (sempre permitido a um administrador: só reduz o risco)."""
        dados = {**(ler(self.data_dir) or {}), "liberado": False}
        dados["bloqueado_por"] = usuario
        dados["bloqueado_em"] = self.relogio().isoformat()
        gravar_atomico(
            self.data_dir / NOME_ARQUIVO, json.dumps(dados, ensure_ascii=False, indent=2)
        )
        self._pendentes.clear()
        return dados


def divergencia(liberado: dict[str, Any] | None, config: dict[str, Any] | None) -> str | None:
    """Diferença entre as frequências liberadas e as do arquivo do MMDVMHost, em texto.

    ``None`` quando batem ou quando não dá para comparar (sem liberação ou sem arquivo).
    """
    if not liberado or not config:
        return None
    diferentes = [
        f"{nome} {faixas.mhz(int(config[campo]))} (liberado {faixas.mhz(int(liberado[campo]))})"
        for nome, campo in (("RX", "rx_hz"), ("TX", "tx_hz"))
        if config.get(campo) and liberado.get(campo) and int(config[campo]) != int(liberado[campo])
    ]
    return "; ".join(diferentes) or None
