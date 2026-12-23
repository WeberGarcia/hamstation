# SPDX-License-Identifier: GPL-3.0-or-later
"""Gravação atômica de arquivos.

O microSD do Raspberry Pi pode corromper um arquivo se a energia cair no meio
da escrita. Por isso o conteúdo é escrito num arquivo temporário na mesma
pasta, sincronizado com o disco e só então renomeado por cima do original.
A renomeação é atômica: o arquivo final fica com o conteúdo antigo ou com o
novo, nunca pela metade.
"""

from __future__ import annotations

import contextlib
import os
import tempfile
from pathlib import Path


def gravar_atomico(destino: Path, conteudo: str) -> None:
    """Grava ``conteudo`` (UTF-8) em ``destino`` de forma atômica."""
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, temporario = tempfile.mkstemp(dir=destino.parent, prefix=f".{destino.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as arquivo:
            arquivo.write(conteudo)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario, destino)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporario)
        raise
