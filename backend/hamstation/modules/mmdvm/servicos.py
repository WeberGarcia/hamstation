# SPDX-License-Identifier: GPL-3.0-or-later
"""Serviços do hotspot: estado e parada rápida (Fase 6, entrega 6c).

Lê o estado dos serviços systemd do MMDVMHost e dos gateways e permite parar
ou iniciar o MMDVMHost. Para não dar ao HamStation Hub poderes de root, os
comandos passam por ``sudo -n`` com uma regra que só autoriza exatamente
``systemctl stop|start`` das unidades do hotspot
(``deploy/linux/99-hamstation-hotspot.sudoers``).

Há dois adaptadores com a mesma interface: o real (systemd) e o simulado,
usado no modo DEMONSTRAÇÃO e nos testes obrigatórios da seção 16.5. No
Windows não há systemd: o controle fica indisponível e o painel diz isso.
"""

from __future__ import annotations

import asyncio
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

#: Unidades de costume no Pi-Star/WPSD e em instalações manuais.
UNIDADES_PADRAO = "mmdvmhost,dmrgateway,ysfgateway,dgidgateway,p25gateway,nxdngateway,ircddbgateway"
#: A unidade que transmite: parar esta para o TX do hotspot.
PRINCIPAL = "mmdvmhost"
#: O Pi-Star tem um temporizador que reinicia o MMDVMHost; ele também é parado.
TEMPORIZADOR = "mmdvmhost.timer"
TEMPO_COMANDO_S = 20.0


@dataclass
class EstadoServico:
    nome: str
    #: active, inactive, failed, activating, deactivating ou desconhecido
    estado: str
    desde: str | None = None
    pid: int | None = None

    @property
    def ativo(self) -> bool:
        return self.estado in ("active", "activating", "reloading")

    def como_dict(self) -> dict[str, object]:
        return {
            "nome": self.nome,
            "estado": self.estado,
            "ativo": self.ativo,
            "desde": self.desde,
            "pid": self.pid,
        }


class ErroServico(Exception):
    pass


class Controle(Protocol):
    disponivel: bool
    motivo: str | None

    async def estados(self) -> list[EstadoServico]: ...
    async def parar(self) -> None: ...
    async def iniciar(self) -> None: ...


async def _rodar(*args: str) -> tuple[int, str]:
    processo = await asyncio.create_subprocess_exec(
        *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT
    )
    try:
        saida, _ = await asyncio.wait_for(processo.communicate(), TEMPO_COMANDO_S)
    except TimeoutError:
        processo.kill()
        raise ErroServico(f"{args[0]} não respondeu em {int(TEMPO_COMANDO_S)} s") from None
    return processo.returncode or 0, saida.decode("utf-8", errors="replace").strip()


class ControleSystemd:
    """Adaptador real: ``systemctl show`` para ler e ``sudo -n systemctl`` para agir."""

    def __init__(self, unidades: str = UNIDADES_PADRAO) -> None:
        self.unidades = [u.strip() for u in unidades.split(",") if u.strip()]
        # Caminho fixo quando existe: é o que a regra do sudo autoriza.
        fixo = Path("/usr/bin/systemctl")
        self.systemctl = str(fixo) if fixo.is_file() else shutil.which("systemctl")
        self.disponivel = sys.platform.startswith("linux") and self.systemctl is not None
        self.motivo = None if self.disponivel else "sem systemd neste computador"

    async def estados(self) -> list[EstadoServico]:
        if not self.disponivel:
            return []
        lista = []
        for unidade in self.unidades:
            codigo, saida = await _rodar(
                str(self.systemctl),
                "show",
                f"{unidade}.service",
                "--no-pager",
                "-p",
                "LoadState,ActiveState,MainPID,ActiveEnterTimestamp",
            )
            if codigo != 0:
                continue
            campos = dict(linha.split("=", 1) for linha in saida.splitlines() if "=" in linha)
            if campos.get("LoadState") != "loaded":
                continue  # unidade que não existe neste sistema
            pid = int(campos.get("MainPID") or 0)
            lista.append(
                EstadoServico(
                    unidade,
                    campos.get("ActiveState", "desconhecido"),
                    campos.get("ActiveEnterTimestamp") or None,
                    pid or None,
                )
            )
        return lista

    async def _sudo(self, acao: str, unidade: str) -> None:
        codigo, saida = await _rodar("sudo", "-n", str(self.systemctl), acao, unidade)
        if codigo != 0:
            raise ErroServico(
                f"systemctl {acao} {unidade} falhou ({saida[:200] or codigo}); confira a regra "
                "do sudo em deploy/linux/99-hamstation-hotspot.sudoers"
            )

    async def parar(self) -> None:
        if not self.disponivel:
            raise ErroServico(self.motivo or "indisponível")
        # O temporizador primeiro, para ele não religar o MMDVMHost em seguida.
        codigo, _ = await _rodar(str(self.systemctl), "cat", TEMPORIZADOR)
        if codigo == 0:
            await self._sudo("stop", TEMPORIZADOR)
        await self._sudo("stop", f"{PRINCIPAL}.service")

    async def iniciar(self) -> None:
        if not self.disponivel:
            raise ErroServico(self.motivo or "indisponível")
        await self._sudo("start", f"{PRINCIPAL}.service")


class ControleSimulado:
    """Adaptador simulado do MMDVM (modo demonstração e testes obrigatórios)."""

    def __init__(self, ativo: bool = True, falhar: bool = False) -> None:
        self.disponivel = True
        self.motivo = None
        self.ativo = ativo
        self.falhar = falhar
        self.comandos: list[str] = []

    async def estados(self) -> list[EstadoServico]:
        estado = "active" if self.ativo else "inactive"
        return [
            EstadoServico(PRINCIPAL, estado, None, 1234 if self.ativo else None),
            EstadoServico("dmrgateway", "active", None, 1235),
            EstadoServico("ysfgateway", "active", None, 1236),
        ]

    async def parar(self) -> None:
        self.comandos.append("parar")
        if self.falhar:
            raise ErroServico("falha simulada")
        self.ativo = False

    async def iniciar(self) -> None:
        self.comandos.append("iniciar")
        if self.falhar:
            raise ErroServico("falha simulada")
        self.ativo = True
