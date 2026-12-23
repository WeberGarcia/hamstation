# SPDX-License-Identifier: GPL-3.0-or-later
"""Instalador do Raspberry Pi (Fase 7a, R1; ADR 0010), em modo simulado.

O instalador gera os arquivos dentro de uma pasta temporária e só mostra os
comandos que mudariam o sistema. A instalação de verdade, com systemd, roda no
job "Instalação no Linux (systemd)" do CI e, no Pi, pelo roteiro
docs/hardware/roteiro-testes-fase7a.md.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ_PROJETO = Path(__file__).resolve().parents[2]
DEPLOY = RAIZ_PROJETO / "deploy" / "linux"
BASH = shutil.which("bash") or "/bin/bash"

pytestmark = pytest.mark.skipif(
    not sys.platform.startswith("linux") or not Path(BASH).exists(),
    reason="instalador do Raspberry Pi OS (Linux)",
)


@pytest.fixture
def fonte(tmp_path: Path) -> Path:
    """Cópia mínima do projeto: os arquivos de deploy e uma interface compilada."""
    destino = tmp_path / "fonte"
    shutil.copytree(DEPLOY, destino / "deploy" / "linux")
    dist = destino / "frontend" / "dist"
    dist.mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>teste</title>", encoding="utf-8")
    return destino


#: Dono da sessão gráfica nos testes: um usuário que existe em todo Linux.
USUARIO_SESSAO = "nobody"


@pytest.fixture
def casa() -> str:
    """Casa do dono da sessão gráfica (o autostart vai para dentro da raiz)."""
    import pwd

    return pwd.getpwnam(USUARIO_SESSAO).pw_dir


def instalar(fonte: Path, raiz: Path, *opcoes: str) -> subprocess.CompletedProcess[str]:
    comando = [
        BASH,
        str(fonte / "deploy" / "linux" / "instalar.sh"),
        "--raiz",
        str(raiz),
        "--simular",
        "--usuario-quiosque",
        USUARIO_SESSAO,
        *opcoes,
    ]
    return subprocess.run(comando, capture_output=True, text=True, check=False)  # noqa: S603


def modo(caminho: Path) -> int:
    return stat.S_IMODE(caminho.stat().st_mode)


def test_instala_arquivos_nos_lugares_certos(fonte: Path, tmp_path: Path, casa: str) -> None:
    raiz = tmp_path / "raiz"
    r = instalar(fonte, raiz)
    assert r.returncode == 0, r.stderr
    assert (raiz / "opt/hamstation-hub/frontend/index.html").is_file()
    assert modo(raiz / "opt/hamstation-hub/bin/quiosque.sh") == 0o755
    assert (raiz / "etc/systemd/system/hamstation-hub.service").is_file()
    assert (raiz / "etc/udev/rules.d/99-hamstation-brilho.rules").is_file()
    assert (raiz / "etc/systemd/journald.conf.d/hamstation-hub.conf").is_file()
    assert (raiz / "var/lib/hamstation-hub").is_dir()
    # Nada muda no sistema de verdade no modo simulado.
    assert "[simulado] systemctl enable hamstation-hub.service" in r.stdout
    assert "[simulado] useradd --system" in r.stdout


def test_regra_do_sudo_so_para_a_parada_rapida(fonte: Path, tmp_path: Path) -> None:
    raiz = tmp_path / "raiz"
    assert instalar(fonte, raiz).returncode == 0
    regra = raiz / "etc/sudoers.d/99-hamstation-hotspot"
    assert modo(regra) == 0o440
    linhas = [
        linha
        for linha in regra.read_text(encoding="utf-8").splitlines()
        if linha.strip() and not linha.startswith("#")
    ]
    assert len(linhas) == 1
    comandos = linhas[0].split("NOPASSWD:", 1)[1].split(",")
    assert [c.strip() for c in comandos] == [
        "/usr/bin/systemctl stop mmdvmhost.service",
        "/usr/bin/systemctl stop mmdvmhost.timer",
        "/usr/bin/systemctl start mmdvmhost.service",
    ]


def test_servico_com_logs_na_memoria_e_protecoes(fonte: Path, tmp_path: Path) -> None:
    raiz = tmp_path / "raiz"
    assert instalar(fonte, raiz).returncode == 0
    unidade = (raiz / "etc/systemd/system/hamstation-hub.service").read_text(encoding="utf-8")
    assert "User=hamstation" in unidade
    assert "Environment=HAMSTATION_LOG_DIR=/run/hamstation-hub" in unidade
    assert "RuntimeDirectory=hamstation-hub" in unidade
    assert "Environment=HAMSTATION_DATA_DIR=/var/lib/hamstation-hub" in unidade
    assert "ProtectSystem=strict" in unidade
    assert "WantedBy=multi-user.target" in unidade
    # Sem estas duas, o sudo da parada rápida não funciona dentro do serviço.
    for proibida in ("NoNewPrivileges=yes", "RestrictSUIDSGID=yes"):
        assert proibida not in unidade
    journal = (raiz / "etc/systemd/journald.conf.d/hamstation-hub.conf").read_text("utf-8")
    assert "Storage=volatile" in journal


def test_ajustes_padrao_seguros_e_sem_segredos(fonte: Path, tmp_path: Path) -> None:
    raiz = tmp_path / "raiz"
    assert instalar(fonte, raiz).returncode == 0
    ajustes = raiz / "etc/hamstation-hub/hamstation-hub.env"
    assert modo(ajustes) == 0o640
    texto = ajustes.read_text(encoding="utf-8")
    assert "HAMSTATION_HOST=127.0.0.1" in texto
    assert "HAMSTATION_DEMO=false" in texto
    assert "SENHA" not in texto.upper().replace("SENHAS DE", "")
    # Uma segunda instalação não apaga o que o operador ajustou.
    ajustes.write_text(texto + "HAMSTATION_PORT=8080\n", encoding="utf-8")
    assert instalar(fonte, raiz).returncode == 0
    assert "HAMSTATION_PORT=8080" in ajustes.read_text(encoding="utf-8")


def test_quiosque_no_inicio_automatico_sem_repetir(fonte: Path, tmp_path: Path, casa: str) -> None:
    raiz = tmp_path / "raiz"
    autostart = raiz / casa.lstrip("/") / ".config/labwc/autostart"
    autostart.parent.mkdir(parents=True)
    autostart.write_text("kanshi &\n", encoding="utf-8")
    assert instalar(fonte, raiz).returncode == 0
    assert instalar(fonte, raiz).returncode == 0
    texto = autostart.read_text(encoding="utf-8")
    assert texto.startswith("kanshi &\n")
    assert texto.count("/opt/hamstation-hub/bin/quiosque.sh &") == 1
    quiosque = (fonte / "deploy/linux/quiosque.sh").read_text(encoding="utf-8")
    assert 'URL="http://127.0.0.1:${PORTA}/?quiosque=1"' in quiosque
    assert "--kiosk" in quiosque


def test_sem_quiosque_nao_mexe_na_sessao(fonte: Path, tmp_path: Path, casa: str) -> None:
    raiz = tmp_path / "raiz"
    assert instalar(fonte, raiz, "--sem-quiosque").returncode == 0
    assert not (raiz / casa.lstrip("/") / ".config/labwc/autostart").exists()


def test_remover_mantem_dados_e_ajustes(fonte: Path, tmp_path: Path, casa: str) -> None:
    raiz = tmp_path / "raiz"
    assert instalar(fonte, raiz).returncode == 0
    (raiz / "var/lib/hamstation-hub/hamstation.db").write_bytes(b"dados")
    r = instalar(fonte, raiz, "--remover")
    assert r.returncode == 0, r.stderr
    assert not (raiz / "opt/hamstation-hub").exists()
    assert not (raiz / "etc/systemd/system/hamstation-hub.service").exists()
    assert not (raiz / "etc/sudoers.d/99-hamstation-hotspot").exists()
    assert (raiz / "var/lib/hamstation-hub/hamstation.db").read_bytes() == b"dados"
    assert (raiz / "etc/hamstation-hub/hamstation-hub.env").is_file()
    # O autostart só tinha o quiosque: some, para o do sistema voltar a valer.
    assert not (raiz / casa.lstrip("/") / ".config/labwc/autostart").exists()


def test_sem_interface_compilada_avisa(fonte: Path, tmp_path: Path) -> None:
    shutil.rmtree(fonte / "frontend" / "dist")
    ambiente = {**os.environ, "PATH": "/usr/bin:/bin"}
    r = subprocess.run(  # noqa: S603
        [
            BASH,
            str(fonte / "deploy/linux/instalar.sh"),
            "--raiz",
            str(tmp_path / "raiz"),
            "--simular",
            "--usuario-quiosque",
            USUARIO_SESSAO,
        ],
        capture_output=True,
        text=True,
        check=False,
        env=ambiente,
    )
    if shutil.which("node", path=ambiente["PATH"]):
        pytest.skip("Node.js em /usr/bin: o instalador compilaria a interface")
    assert r.returncode != 0
    assert "interface não está compilada" in r.stderr


def test_simular_exige_raiz(fonte: Path) -> None:
    r = subprocess.run(  # noqa: S603
        [BASH, str(fonte / "deploy/linux/instalar.sh"), "--simular"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode != 0
    assert "--simular pede --raiz" in r.stderr
