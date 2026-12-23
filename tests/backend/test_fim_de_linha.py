# SPDX-License-Identifier: GPL-3.0-or-later
"""Arquivos do Raspberry Pi com fim de linha LF (Fase 7a, R1).

Um pacote montado no Windows com CRLF fazia o instalador parar em "a regra do
sudo não passou no visudo". O ``.gitattributes`` fixa LF em ``deploy/linux``;
este teste roda também no checkout do Windows do CI.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
DEPLOY = RAIZ / "deploy" / "linux"
ARQUIVOS = sorted(p for p in DEPLOY.iterdir() if p.is_file())


def test_ha_arquivos_de_deploy() -> None:
    nomes = {p.name for p in ARQUIVOS}
    assert {"instalar.sh", "99-hamstation-hotspot.sudoers", "hamstation-hub.service"} <= nomes


@pytest.mark.parametrize("arquivo", ARQUIVOS, ids=lambda p: p.name)
def test_arquivo_do_pi_sem_crlf(arquivo: Path) -> None:
    assert b"\r" not in arquivo.read_bytes(), f"{arquivo.name} tem CR (fim de linha do Windows)"


@pytest.mark.skipif(shutil.which("git") is None or not (RAIZ / ".git").exists(), reason="sem git")
@pytest.mark.parametrize("arquivo", ARQUIVOS, ids=lambda p: p.name)
def test_gitattributes_fixa_lf(arquivo: Path) -> None:
    git = shutil.which("git") or "git"
    saida = subprocess.run(  # noqa: S603
        [git, "check-attr", "eol", "--", arquivo.relative_to(RAIZ).as_posix()],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert saida.strip().endswith("eol: lf"), saida


@pytest.mark.skipif(shutil.which("git") is None or not (RAIZ / ".git").exists(), reason="sem git")
def test_pacote_montado_como_no_windows_sai_com_lf() -> None:
    """``git archive`` com ``core.autocrlf=true`` (o padrão do Git no Windows)."""
    import io
    import tarfile

    git = shutil.which("git") or "git"
    pacote = subprocess.run(  # noqa: S603
        [git, "-c", "core.autocrlf=true", "archive", "--format=tar", "HEAD", "deploy/linux"],
        cwd=RAIZ,
        capture_output=True,
        check=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(pacote)) as tar:
        membros = [m for m in tar.getmembers() if m.isfile()]
        assert membros
        for membro in membros:
            conteudo = tar.extractfile(membro)
            assert conteudo is not None
            assert b"\r" not in conteudo.read(), f"{membro.name} saiu com CRLF"
