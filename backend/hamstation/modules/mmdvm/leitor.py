# SPDX-License-Identifier: GPL-3.0-or-later
"""Acompanha o arquivo de log do MMDVMHost, como um ``tail -f``.

Com rotação diária (o padrão do Pi-Star e do WPSD), o arquivo de cada dia se
chama ``<pasta>/<prefixo>-AAAA-MM-DD.log``, com a data em UTC; sem rotação,
``<pasta>/<prefixo>.log``. Na virada do dia o leitor termina o arquivo
anterior e passa para o novo. Se o arquivo encolher (foi recriado), recomeça
do início.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

#: Na primeira leitura, até quanto do arquivo do dia é lido (os mais recentes).
INICIO_MAXIMO_BYTES = 2 * 1024 * 1024
#: Uma leitura nunca traz mais do que isso de uma vez.
LEITURA_MAXIMA_BYTES = 512 * 1024


class LeitorLog:
    def __init__(
        self,
        pasta: Path,
        prefixo: str = "MMDVM",
        rotacao: bool = True,
        relogio: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.pasta = pasta
        self.prefixo = prefixo
        self.rotacao = rotacao
        self.relogio = relogio
        self.atual: Path | None = None
        self._posicao = 0
        self._resto = b""

    def caminho(self, dia: datetime) -> Path:
        if not self.rotacao:
            return self.pasta / f"{self.prefixo}.log"
        return self.pasta / f"{self.prefixo}-{dia.astimezone(UTC):%Y-%m-%d}.log"

    def existe(self) -> bool:
        return self.caminho(self.relogio()).is_file()

    def _ler(self, caminho: Path) -> list[str]:
        try:
            tamanho = caminho.stat().st_size
        except FileNotFoundError:
            return []
        if tamanho < self._posicao:
            self._posicao, self._resto = 0, b""
        if tamanho == self._posicao:
            return []
        with caminho.open("rb") as arquivo:
            arquivo.seek(self._posicao)
            bloco = arquivo.read(LEITURA_MAXIMA_BYTES)
        self._posicao += len(bloco)
        dados = self._resto + bloco
        linhas = dados.split(b"\n")
        self._resto = linhas.pop()
        return [linha.decode("utf-8", errors="replace").rstrip("\r") for linha in linhas if linha]

    def ler_novas(self) -> list[str]:
        """Linhas completas que chegaram desde a última chamada."""
        caminho = self.caminho(self.relogio())
        linhas: list[str] = []
        if caminho != self.atual:
            if self.atual is not None:
                # Termina o arquivo do dia anterior antes de trocar.
                linhas += self._ler(self.atual)
                self._posicao = 0
            else:
                tamanho = caminho.stat().st_size if caminho.is_file() else 0
                self._posicao = max(0, tamanho - INICIO_MAXIMO_BYTES)
            self.atual, self._resto = caminho, b""
            if self._posicao:
                # Começou no meio de uma linha: descarta até a próxima.
                linhas_iniciais = self._ler(caminho)
                return linhas + linhas_iniciais[1:]
        return linhas + self._ler(caminho)
