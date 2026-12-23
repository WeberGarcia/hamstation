# SPDX-License-Identifier: GPL-3.0-or-later
"""Indicativos e países procurados: alertas do DX Monitor (entrega 4d).

O operador cadastra os indicativos (com ``*`` no fim para um prefixo, como
``3Y0*``) e os países (entidades DXCC do cty.dat) que quer trabalhar. Quando
um deles aparece no cluster, a central de alertas avisa (categoria "DX").
Quando o próprio indicativo da estação é spotado, avisa na categoria
"Fui spotado".

Para não virar ruído:

* cada indicativo avisa uma vez por banda dentro do intervalo escolhido
  (30 min por padrão), e o "fui spotado" uma vez por banda no mesmo intervalo;
* spots antigos (os que o cluster repete na entrada) não avisam;
* spots de skimmer (RBN) podem ficar de fora dos procurados.

As preferências ficam em ``dx_procurados.json`` na pasta de dados, com
gravação atômica, e o módulo DX relê o arquivo quando ele muda.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator

from hamstation.core.alertas import Nivel
from hamstation.core.arquivos import gravar_atomico
from hamstation.modules.dx.spots import FAIXAS, Spot, mesmo_indicativo

NOME_ARQUIVO = "dx_procurados.json"
MAXIMO_ITENS = 200
#: Spots mais velhos que isto (repetidos pelo cluster na entrada) não avisam.
IDADE_MAXIMA = timedelta(minutes=15)
#: Intervalo mínimo entre duas leituras do arquivo de preferências.
INTERVALO_RELEITURA_S = 5.0

INDICATIVO = re.compile(r"^[A-Z0-9/]{1,20}\*?$")
NOMES_FAIXA = {nome for nome, _inicio, _fim in FAIXAS}


class Procurados(BaseModel):
    indicativos: list[str] = Field(default_factory=list)
    paises: list[str] = Field(default_factory=list)
    #: Vazio = qualquer banda.
    faixas: list[str] = Field(default_factory=list)
    incluir_skimmers: bool = True
    avisar_spotado: bool = True
    intervalo_min: int = Field(30, ge=5, le=240)

    @field_validator("indicativos")
    @classmethod
    def _indicativos(cls, valores: list[str]) -> list[str]:
        limpos: list[str] = []
        for valor in valores:
            v = valor.strip().upper()
            if not v:
                continue
            if not INDICATIVO.fullmatch(v) or v == "*":
                raise ValueError(f"indicativo inválido: {valor}")
            if v not in limpos:
                limpos.append(v)
        if len(limpos) > MAXIMO_ITENS:
            raise ValueError(f"no máximo {MAXIMO_ITENS} indicativos")
        return limpos

    @field_validator("paises")
    @classmethod
    def _paises(cls, valores: list[str]) -> list[str]:
        limpos: list[str] = []
        for valor in valores:
            v = " ".join(valor.split())
            if not v:
                continue
            if len(v) > 60:
                raise ValueError(f"nome de país longo demais: {v[:20]}…")
            if v.casefold() not in (x.casefold() for x in limpos):
                limpos.append(v)
        if len(limpos) > MAXIMO_ITENS:
            raise ValueError(f"no máximo {MAXIMO_ITENS} países")
        return limpos

    @field_validator("faixas")
    @classmethod
    def _faixas(cls, valores: list[str]) -> list[str]:
        for valor in valores:
            if valor not in NOMES_FAIXA:
                raise ValueError(f"banda desconhecida: {valor}")
        return sorted(set(valores), key=[n for n, _i, _f in FAIXAS].index)


def carregar_procurados(data_dir: Path) -> Procurados:
    caminho = Path(data_dir) / NOME_ARQUIVO
    if not caminho.exists():
        return Procurados()
    return Procurados.model_validate_json(caminho.read_text(encoding="utf-8"))


def salvar_procurados(data_dir: Path, procurados: Procurados) -> None:
    conteudo = json.dumps(procurados.model_dump(mode="json"), ensure_ascii=False, indent=2)
    gravar_atomico(Path(data_dir) / NOME_ARQUIVO, conteudo + "\n")


def indicativo_procurado(indicativo: str, lista: list[str]) -> str | None:
    """Devolve o item da lista que casa com o indicativo (exato, portátil ou prefixo)."""
    alvo = indicativo.upper()
    for item in lista:
        if item.endswith("*"):
            if any(parte.startswith(item[:-1]) for parte in alvo.split("/")):
                return item
        elif mesmo_indicativo(alvo, item):
            return item
    return None


def _khz(khz: float) -> str:
    return f"{khz:,.1f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def _modo(spot: Spot) -> str:
    return f" {spot.modo}" if spot.modo else ""


class VigiaDx:
    """Decide quais spots viram alerta. Não fala com o banco nem com a rede."""

    def __init__(
        self, data_dir: Path, relogio: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._caminho = Path(data_dir) / NOME_ARQUIVO
        self._relogio = relogio
        self._mtime: float | None = None
        self._proxima_leitura = 0.0
        self._avisados: dict[str, datetime] = {}
        self.procurados = Procurados()
        self.erro: str | None = None
        self.recarregar(forcar=True)

    def recarregar(self, forcar: bool = False) -> None:
        agora = time.monotonic()
        if not forcar and agora < self._proxima_leitura:
            return
        self._proxima_leitura = agora + INTERVALO_RELEITURA_S
        try:
            mtime = self._caminho.stat().st_mtime
        except FileNotFoundError:
            self.procurados, self._mtime = Procurados(), None
            return
        if mtime == self._mtime and not forcar:
            return
        self._mtime = mtime
        try:
            self.procurados = Procurados.model_validate_json(
                self._caminho.read_text(encoding="utf-8")
            )
            self.erro = None
        except ValueError as erro:  # arquivo editado à mão com erro: mantém o anterior
            self.erro = str(erro)

    def motivo(self, spot: Spot) -> str | None:
        """Por que o spot interessa: o indicativo ou o país procurado (ou None)."""
        p = self.procurados
        if p.faixas and spot.faixa not in p.faixas:
            return None
        if spot.skimmer and not p.incluir_skimmers:
            return None
        item = indicativo_procurado(spot.indicativo, p.indicativos)
        if item:
            return f"indicativo {item}"
        if spot.pais and spot.pais.casefold() in (x.casefold() for x in p.paises):
            return f"país {spot.pais}"
        return None

    def _pode_avisar(self, chave: str, agora: datetime) -> bool:
        ultimo = self._avisados.get(chave)
        if ultimo is not None and agora - ultimo < timedelta(minutes=self.procurados.intervalo_min):
            return False
        self._avisados[chave] = agora
        if len(self._avisados) > 5000:  # esquece os avisos velhos
            limite = agora - timedelta(hours=4)
            self._avisados = {c: t for c, t in self._avisados.items() if t >= limite}
        return True

    def avaliar(self, spot: Spot, indicativo_estacao: str | None) -> list[dict[str, Any]]:
        """Alertas que o spot gera (argumentos para ``MotorAlertas.disparar``)."""
        self.recarregar()
        agora = self._relogio()
        if agora - spot.hora > IDADE_MAXIMA:
            return []
        faixa = spot.faixa or "fora das bandas"
        dados = {"indicativo": spot.indicativo, "khz": spot.khz, "faixa": spot.faixa}
        if indicativo_estacao and mesmo_indicativo(spot.indicativo, indicativo_estacao):
            if not self.procurados.avisar_spotado:
                return []
            if not self._pode_avisar(f"spotado|{faixa}", agora):
                return []
            sinal = f", {spot.snr_db} dB" if spot.snr_db is not None else ""
            quem = "o skimmer" if spot.skimmer else ""
            return [
                {
                    "categoria": "spotado",
                    "nivel": Nivel.INFO,
                    "titulo": f"Você foi spotado em {faixa}",
                    "mensagem": (
                        f"{quem + ' ' if quem else ''}{spot.spotter} ouviu {spot.indicativo} em "
                        f"{_khz(spot.khz)} kHz{_modo(spot)}{sinal}."
                    ),
                    "chave": f"dx.spotado.{faixa}",
                    "dados": dados,
                }
            ]
        motivo = self.motivo(spot)
        if motivo is None:
            return []
        if not self._pode_avisar(f"dx|{spot.indicativo}|{faixa}", agora):
            return []
        pais = f" ({spot.pais})" if spot.pais else ""
        return [
            {
                "categoria": "dx",
                "nivel": Nivel.ATENCAO,
                "titulo": f"{spot.indicativo} no ar em {faixa}",
                "mensagem": (
                    f"{spot.indicativo}{pais} em {_khz(spot.khz)} kHz{_modo(spot)}, "
                    f"spotado por {spot.spotter}. Procurado pelo {motivo}."
                ),
                "chave": f"dx.procurado.{spot.indicativo}.{faixa}",
                "dados": {**dados, "motivo": motivo},
            }
        ]
