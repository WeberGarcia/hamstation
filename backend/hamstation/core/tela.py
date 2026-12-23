# SPDX-License-Identifier: GPL-3.0-or-later
"""Brilho da tela da estação (seção 18: controle de brilho e modo noturno).

No Raspberry Pi, a luz de fundo da tela DSI é controlada pelo kernel em
``/sys/class/backlight/<dispositivo>/brightness``. No PC (ou sem tela DSI) não
há esse controle e a interface escurece a imagem por software.

Para o serviço gravar o brilho sem rodar como root, uma regra do udev dá
permissão de escrita ao grupo ``video`` (veja ``deploy/linux``).
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

#: Nunca apagar a tela por completo: com 0 % ninguém consegue tocar para voltar.
BRILHO_MINIMO = 10


class EstadoTela(BaseModel):
    disponivel: bool
    dispositivo: str | None = None
    brilho: int | None = None
    motivo: str | None = None


class SemPermissao(Exception):
    """O sistema recusou a gravação do brilho."""


class Tela:
    def __init__(self, base: Path) -> None:
        self.base = Path(base)

    def _dispositivo(self) -> Path | None:
        if not self.base.is_dir():
            return None
        for pasta in sorted(self.base.iterdir()):
            if (pasta / "brightness").is_file() and (pasta / "max_brightness").is_file():
                return pasta
        return None

    @staticmethod
    def _maximo(pasta: Path) -> int:
        return max(1, int((pasta / "max_brightness").read_text().strip()))

    def estado(self) -> EstadoTela:
        pasta = self._dispositivo()
        if pasta is None:
            return EstadoTela(
                disponivel=False, motivo="Esta tela não tem controle de brilho pelo sistema."
            )
        atual = int((pasta / "brightness").read_text().strip())
        return EstadoTela(
            disponivel=True,
            dispositivo=pasta.name,
            brilho=round(atual * 100 / self._maximo(pasta)),
        )

    def definir_brilho(self, percentual: int) -> EstadoTela:
        pasta = self._dispositivo()
        if pasta is None:
            return self.estado()
        percentual = max(BRILHO_MINIMO, min(100, percentual))
        valor = max(1, round(percentual * self._maximo(pasta) / 100))
        try:
            (pasta / "brightness").write_text(f"{valor}\n")
        except PermissionError as erro:
            raise SemPermissao(
                "Sem permissão para mudar o brilho. Instale a regra do udev "
                "(deploy/linux/99-hamstation-brilho.rules)."
            ) from erro
        return self.estado()
