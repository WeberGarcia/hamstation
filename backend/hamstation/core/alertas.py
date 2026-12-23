# SPDX-License-Identifier: GPL-3.0-or-later
"""Motor de alertas (seção 17 do Prompt Mestre).

Regras de comportamento:

* Cada evento avisa uma vez: uma condição (por exemplo, "internet fora")
  gera um alerta quando começa e não se repete enquanto persistir.
* Cada categoria pode ser desativada, exceto as de segurança (TX e proteção
  da estação).
* O horário de silêncio não apaga nada: o alerta entra no histórico marcado
  como silencioso, sem som nem aviso na tela. Alertas de segurança nunca são
  silenciados.

O histórico fica na tabela ``alertas``; as preferências, em ``alertas.json``
na pasta de dados (gravação atômica), junto do cadastro da estação.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, time
from enum import StrEnum
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import structlog
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select, update
from sqlalchemy.orm import sessionmaker

from hamstation.core.arquivos import gravar_atomico
from hamstation.core.db import agora_utc
from hamstation.core.eventos import Barramento, Mensagem, Natureza
from hamstation.core.modelos import AlertaRegistro

NOME_ARQUIVO_PREFERENCIAS = "alertas.json"

log = structlog.get_logger("hamstation.alertas")


class Nivel(StrEnum):
    INFO = "info"
    ATENCAO = "atencao"
    PERIGO = "perigo"


@dataclass(frozen=True)
class Categoria:
    id: str
    nome: str
    descricao: str
    seguranca: bool = False


#: Categorias da seção 17. As de segurança não podem ser desativadas nem silenciadas.
CATEGORIAS: dict[str, Categoria] = {
    c.id: c
    for c in (
        Categoria(
            "tx",
            "Transmissão do hotspot",
            "TX do hotspot habilitado, frequência fora da licença e recusas",
            True,
        ),
        Categoria(
            "protecao", "Proteção da estação", "Risco de raios e tempestade, desconectar", True
        ),
        Categoria("sistema", "Sistema", "Temperatura, módulos com falha e testes"),
        Categoria("conectividade", "Conectividade", "Queda e volta da internet"),
        Categoria("propagacao", "Propagação", "Aberturas de bandas e mudanças do Kp"),
        Categoria("solar", "Atividade solar", "Erupções e tempestades geomagnéticas"),
        Categoria("dx", "DX", "Indicativos monitorados no DX Cluster"),
        Categoria("spotado", "Fui spotado", "Seu indicativo no Cluster ou na RBN"),
        Categoria("satelites", "Satélites", "Passagens próximas"),
        Categoria("hotspot", "Hotspot", "Mudanças de estado do MMDVM"),
        Categoria("clima", "Meteorologia", "Alertas oficiais do INMET"),
        Categoria("rodada", "Rodadas", "Início de rodadas agendadas"),
    )
}


class Silencio(BaseModel):
    ativo: bool = False
    inicio: str = "22:00"
    fim: str = "07:00"

    @field_validator("inicio", "fim")
    @classmethod
    def _hora_valida(cls, valor: str) -> str:
        try:
            return time.fromisoformat(valor).strftime("%H:%M")
        except ValueError as erro:
            raise ValueError(f"horário inválido (use HH:MM): {valor}") from erro

    def cobre(self, local: time) -> bool:
        if not self.ativo:
            return False
        inicio, fim = time.fromisoformat(self.inicio), time.fromisoformat(self.fim)
        if inicio == fim:
            return False
        if inicio < fim:
            return inicio <= local < fim
        return local >= inicio or local < fim  # atravessa a meia-noite


class PreferenciasAlertas(BaseModel):
    categorias_desativadas: list[str] = Field(default_factory=list)
    silencio: Silencio = Field(default_factory=Silencio)
    som: bool = True

    @field_validator("categorias_desativadas")
    @classmethod
    def _so_categorias_validas(cls, valores: list[str]) -> list[str]:
        for valor in valores:
            categoria = CATEGORIAS.get(valor)
            if categoria is None:
                raise ValueError(f"categoria desconhecida: {valor}")
            if categoria.seguranca:
                raise ValueError(f"alertas de segurança não podem ser desativados: {valor}")
        return sorted(set(valores))


class Alerta(BaseModel):
    id: int
    criado_em: datetime
    categoria: str
    categoria_nome: str
    seguranca: bool
    nivel: Nivel
    titulo: str
    mensagem: str
    chave: str | None = None
    silencioso: bool = False
    natureza: Natureza = Natureza.MEDIDO
    lido_em: datetime | None = None
    dados: dict[str, Any] | None = None

    @classmethod
    def do_registro(cls, r: AlertaRegistro) -> Alerta:
        categoria = CATEGORIAS[r.categoria]
        return cls(
            id=r.id,
            criado_em=r.criado_em,
            categoria=r.categoria,
            categoria_nome=categoria.nome,
            seguranca=categoria.seguranca,
            nivel=Nivel(r.nivel),
            titulo=r.titulo,
            mensagem=r.mensagem,
            chave=r.chave,
            silencioso=r.silencioso,
            natureza=Natureza(r.natureza),
            lido_em=r.lido_em,
            dados=r.dados,
        )


def carregar_preferencias(data_dir: Path) -> PreferenciasAlertas:
    caminho = Path(data_dir) / NOME_ARQUIVO_PREFERENCIAS
    if not caminho.exists():
        return PreferenciasAlertas()
    return PreferenciasAlertas.model_validate_json(caminho.read_text(encoding="utf-8"))


class MotorAlertas:
    def __init__(
        self,
        barramento: Barramento,
        sessoes: sessionmaker,
        data_dir: Path,
        fuso_horario: str,
        relogio: Callable[[], datetime] = agora_utc,
    ) -> None:
        self._barramento = barramento
        self._sessoes = sessoes
        self._data_dir = Path(data_dir)
        self._fuso = ZoneInfo(fuso_horario)
        self._relogio = relogio
        self._ativas: set[str] = set()
        self.preferencias = carregar_preferencias(self._data_dir)

    def trocar_fuso(self, fuso_horario: str) -> None:
        """Novo fuso do cadastro da estação (horário de silêncio)."""
        self._fuso = ZoneInfo(fuso_horario)

    # Preferências -----------------------------------------------------------

    def salvar_preferencias(self, preferencias: PreferenciasAlertas) -> None:
        conteudo = json.dumps(preferencias.model_dump(mode="json"), ensure_ascii=False, indent=2)
        gravar_atomico(self._data_dir / NOME_ARQUIVO_PREFERENCIAS, conteudo + "\n")
        self.preferencias = preferencias

    def em_silencio(self, agora: datetime | None = None) -> bool:
        local = (agora or self._relogio()).astimezone(self._fuso).time()
        return self.preferencias.silencio.cobre(local)

    # Disparo ---------------------------------------------------------------

    def disparar(
        self,
        *,
        categoria: str,
        nivel: Nivel,
        titulo: str,
        mensagem: str,
        chave: str | None = None,
        dados: dict[str, Any] | None = None,
    ) -> Alerta | None:
        """Registra e publica um alerta. Devolve None se a categoria estiver desativada."""
        info = CATEGORIAS[categoria]
        if not info.seguranca and categoria in self.preferencias.categorias_desativadas:
            return None
        agora = self._relogio()
        silencioso = not info.seguranca and self.em_silencio(agora)
        natureza = Natureza.SIMULADO if self._barramento.demo else Natureza.MEDIDO
        with self._sessoes() as sessao:
            registro = AlertaRegistro(
                criado_em=agora,
                categoria=categoria,
                nivel=nivel.value,
                titulo=titulo,
                mensagem=mensagem,
                chave=chave,
                silencioso=silencioso,
                natureza=natureza.value,
                dados=dados,
            )
            sessao.add(registro)
            sessao.commit()
            alerta = Alerta.do_registro(registro)
        log.info("alerta", categoria=categoria, nivel=nivel.value, titulo=titulo)
        self._barramento.publicar(
            Mensagem(
                topico="alertas.novo",
                fonte="motor de alertas",
                obtido_em=agora,
                dados=alerta.model_dump(mode="json"),
            )
        )
        self._publicar_resumo()
        return alerta

    def condicao(
        self,
        chave: str,
        ativa: bool,
        *,
        categoria: str,
        nivel: Nivel,
        titulo: str,
        mensagem: str,
        titulo_normal: str | None = None,
        mensagem_normal: str = "",
        dados: dict[str, Any] | None = None,
    ) -> Alerta | None:
        """Avisa uma vez quando a condição começa e, se pedido, quando ela termina."""
        if ativa and chave not in self._ativas:
            self._ativas.add(chave)
            return self.disparar(
                categoria=categoria,
                nivel=nivel,
                titulo=titulo,
                mensagem=mensagem,
                chave=chave,
                dados=dados,
            )
        if not ativa and chave in self._ativas:
            self._ativas.discard(chave)
            if titulo_normal:
                return self.disparar(
                    categoria=categoria,
                    nivel=Nivel.INFO,
                    titulo=titulo_normal,
                    mensagem=mensagem_normal,
                    chave=chave,
                    dados=dados,
                )
        return None

    # Histórico -------------------------------------------------------------

    def listar(self, limite: int = 100, so_nao_lidos: bool = False) -> list[Alerta]:
        consulta = select(AlertaRegistro).order_by(AlertaRegistro.id.desc()).limit(limite)
        if so_nao_lidos:
            consulta = consulta.where(AlertaRegistro.lido_em.is_(None))
        with self._sessoes() as sessao:
            return [Alerta.do_registro(r) for r in sessao.scalars(consulta)]

    def nao_lidos(self) -> int:
        with self._sessoes() as sessao:
            consulta = select(func.count()).where(AlertaRegistro.lido_em.is_(None))
            return sessao.scalar(consulta) or 0

    def marcar_lidos(self, ids: list[int] | None = None) -> int:
        """Marca como lidos os alertas indicados (ou todos). Devolve quantos mudaram."""
        comando = (
            update(AlertaRegistro)
            .where(AlertaRegistro.lido_em.is_(None))
            .values(lido_em=self._relogio())
        )
        if ids is not None:
            comando = comando.where(AlertaRegistro.id.in_(ids))
        with self._sessoes() as sessao:
            alterados = sessao.execute(comando).rowcount
            sessao.commit()
        self._publicar_resumo()
        return alterados

    def _publicar_resumo(self) -> None:
        self._barramento.publicar(
            Mensagem(
                topico="alertas.resumo",
                fonte="motor de alertas",
                dados={"nao_lidos": self.nao_lidos()},
            )
        )
