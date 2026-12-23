# SPDX-License-Identifier: GPL-3.0-or-later
"""Módulo "system": relógios, estado do computador e da internet.

Publica ``system.status`` a cada ``intervalo`` segundos. A conexão com a
internet é testada com menos frequência, abrindo uma conexão TCP (sem enviar
dados) para servidores públicos configuráveis.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import psutil

from hamstation.core.alertas import Nivel
from hamstation.core.eventos import Mensagem
from hamstation.core.fontes import Fonte
from hamstation.modules.base import Contexto, StationModule

# Servidores DNS públicos, porta 53/TCP: só abrimos e fechamos a conexão.
ALVOS_INTERNET: tuple[tuple[str, int], ...] = (("1.1.1.1", 53), ("8.8.8.8", 53))

# Temperatura da CPU: avisa a partir de 80 °C e só volta ao normal abaixo de 75 °C,
# para não alternar avisos quando a leitura oscila perto do limite.
TEMPERATURA_ALERTA = 80.0
TEMPERATURA_NORMAL = 75.0
# A internet só é dada como fora depois de duas verificações seguidas sem resposta.
FALHAS_PARA_ALERTA = 2

VerificadorInternet = Callable[[], Awaitable[float | None]]


async def medir_internet(
    alvos: tuple[tuple[str, int], ...] = ALVOS_INTERNET, limite: float = 3.0
) -> float | None:
    """Latência em milissegundos até o primeiro alvo que responder, ou None."""
    for host, porta in alvos:
        inicio = time.perf_counter()
        try:
            _, escritor = await asyncio.wait_for(asyncio.open_connection(host, porta), limite)
        except (OSError, TimeoutError):
            continue
        escritor.close()
        with contextlib.suppress(OSError):
            await escritor.wait_closed()
        return round((time.perf_counter() - inicio) * 1000, 1)
    return None


def temperatura_cpu() -> float | None:
    """Temperatura da CPU em °C quando o sistema informa (Linux/Raspberry Pi)."""
    leitor = getattr(psutil, "sensors_temperatures", None)
    if leitor is None:
        return None
    try:
        sensores = leitor()
    except (OSError, RuntimeError):
        return None
    for nome in ("cpu_thermal", "coretemp", "k10temp", "acpitz"):
        if sensores.get(nome):
            return round(sensores[nome][0].current, 1)
    return None


class SystemModule(StationModule):
    nome = "system"
    descricao = "Relógios, uso do computador e conexão com a internet"

    def __init__(
        self,
        intervalo: float = 2.0,
        intervalo_internet: float = 30.0,
        verificar_internet: VerificadorInternet = medir_internet,
    ) -> None:
        self.intervalo = intervalo
        self.intervalo_internet = intervalo_internet
        self.verificar_internet = verificar_internet
        self._latencia: float | None = None
        self._ultima_verificacao = float("-inf")
        self._falhas_internet = 0
        self._quente = False

    def registrar_fontes(self, contexto: Contexto) -> None:
        contexto.fontes.registrar(
            Fonte(
                id="system.computador",
                nome="Computador local",
                modulo=self.nome,
                descricao="CPU, memória, temperatura e relógio deste computador",
                intervalo_s=self.intervalo,
            )
        )
        contexto.fontes.registrar(
            Fonte(
                id="system.internet",
                nome="Teste de conexão",
                modulo=self.nome,
                descricao="Conexão TCP com servidores DNS públicos, sem enviar dados",
                endereco=", ".join(f"{h}:{p}" for h, p in ALVOS_INTERNET),
                intervalo_s=self.intervalo_internet,
            )
        )

    def alertar_internet(self, contexto: Contexto) -> None:
        contexto.alertas.condicao(
            "system.internet",
            self._falhas_internet >= FALHAS_PARA_ALERTA,
            categoria="conectividade",
            nivel=Nivel.ATENCAO,
            titulo="Sem conexão com a internet",
            mensagem="Os módulos que dependem da internet ficam sem dados novos até a volta.",
            titulo_normal="Internet restabelecida",
            mensagem_normal="A conexão voltou a responder.",
        )

    def alertar_temperatura(self, contexto: Contexto, temperatura: float | None) -> None:
        if temperatura is None:
            return
        if temperatura >= TEMPERATURA_ALERTA:
            self._quente = True
        elif temperatura < TEMPERATURA_NORMAL:
            self._quente = False
        contexto.alertas.condicao(
            "system.temperatura",
            self._quente,
            categoria="sistema",
            nivel=Nivel.ATENCAO,
            titulo=f"CPU quente: {temperatura:.0f} °C",
            mensagem="Verifique a ventilação; acima de 85 °C o Raspberry Pi reduz a velocidade.",
            titulo_normal="Temperatura da CPU normalizada",
            mensagem_normal=f"A CPU voltou para {temperatura:.0f} °C.",
        )

    async def coletar(self, contexto: Contexto) -> Mensagem:
        self.registrar_fontes(contexto)
        if time.monotonic() - self._ultima_verificacao >= self.intervalo_internet:
            self._latencia = await self.verificar_internet()
            self._ultima_verificacao = time.monotonic()
            if self._latencia is None:
                self._falhas_internet += 1
                contexto.fontes.falha("system.internet", "nenhum servidor respondeu")
            else:
                self._falhas_internet = 0
                contexto.fontes.sucesso("system.internet")
            self.alertar_internet(contexto)

        agora = datetime.now(UTC)
        fuso = ZoneInfo(contexto.estacao.fuso_horario)
        memoria = psutil.virtual_memory()
        temperatura = temperatura_cpu()
        self.alertar_temperatura(contexto, temperatura)
        contexto.fontes.sucesso("system.computador")
        return Mensagem(
            topico="system.status",
            fonte="computador local",
            obtido_em=agora,
            dados={
                "horario_utc": agora.isoformat(),
                "horario_local": agora.astimezone(fuso).isoformat(),
                "fuso_horario": contexto.estacao.fuso_horario,
                "cpu_percent": psutil.cpu_percent(interval=None),
                "memoria_percent": memoria.percent,
                "temperatura_cpu": temperatura,
                "ligado_desde": datetime.fromtimestamp(psutil.boot_time(), UTC).isoformat(),
                "internet": {
                    "online": self._latencia is not None,
                    "latencia_ms": self._latencia,
                },
            },
        )

    async def executar(self, contexto: Contexto) -> None:
        psutil.cpu_percent(interval=None)  # a primeira leitura sempre vem 0
        while True:
            contexto.barramento.publicar(await self.coletar(contexto))
            await asyncio.sleep(self.intervalo)
