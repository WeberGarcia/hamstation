# SPDX-License-Identifier: GPL-3.0-or-later
"""Cliente HTTP comum das fontes públicas (seção 19 do Prompt Mestre).

* Respeita os servidores: cada endereço tem um intervalo mínimo entre
  consultas; dentro dele, devolve a cópia guardada sem ir à rede.
* Usa ETag/Last-Modified: se nada mudou, o servidor responde 304 e a cópia
  guardada é reaproveitada.
* Guarda a última resposta boa em disco (pasta ``cache``), para que uma
  reinicialização sem internet ainda mostre os últimos dados, com o horário
  em que foram obtidos.
* Identifica-se com um User-Agent próprio, sem dados do operador.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx2
import structlog

from hamstation import __version__
from hamstation.core.arquivos import gravar_atomico

USER_AGENT = f"HamStation-Hub/{__version__} (software livre, GPL-3.0)"

log = structlog.get_logger("hamstation.http")


class ErroFonte(Exception):
    """A fonte não respondeu ou respondeu algo inesperado."""


@dataclass
class Resposta:
    dados: Any
    obtido_em: datetime
    #: True quando veio da cópia guardada (servidor não consultado ou sem mudança).
    do_cache: bool


class ClienteHTTP:
    def __init__(
        self,
        pasta_cache: Path,
        transporte: httpx2.AsyncBaseTransport | None = None,
        tempo_limite: float = 15.0,
    ) -> None:
        self.pasta_cache = Path(pasta_cache)
        self._cliente = httpx2.AsyncClient(
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json, text/plain;q=0.9, */*;q=0.5",
            },
            timeout=tempo_limite,
            follow_redirects=True,
            transport=transporte,
        )
        self._ultima_consulta: dict[str, float] = {}

    async def fechar(self) -> None:
        await self._cliente.aclose()

    def _arquivo(self, url: str) -> Path:
        return self.pasta_cache / f"{hashlib.sha256(url.encode()).hexdigest()[:24]}.json"

    def ler_cache(self, url: str) -> dict[str, Any] | None:
        arquivo = self._arquivo(url)
        if not arquivo.exists():
            return None
        try:
            return json.loads(arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _gravar_cache(self, url: str, registro: dict[str, Any]) -> None:
        try:
            gravar_atomico(self._arquivo(url), json.dumps(registro, ensure_ascii=False))
        except OSError:
            log.warning("cache_nao_gravado", url=url)

    async def obter_json(
        self,
        url: str,
        intervalo_minimo: float = 60.0,
        guardar: bool = True,
        texto: bool = False,
    ) -> Resposta:
        """JSON do endereço, consultando a rede no máximo uma vez por ``intervalo_minimo``.

        Com ``guardar=False`` nada é gravado em disco: serve para arquivos
        grandes que só alimentam o histórico (poupa o microSD). Com
        ``texto=True`` devolve o conteúdo como texto (tabelas e XML).
        """
        guardado = self.ler_cache(url) if guardar else None
        agora = time.monotonic()
        ultima = self._ultima_consulta.get(url)
        if guardado and ultima is not None and agora - ultima < intervalo_minimo:
            return Resposta(guardado["dados"], datetime.fromisoformat(guardado["obtido_em"]), True)

        cabecalhos = {}
        if guardado:
            if guardado.get("etag"):
                cabecalhos["If-None-Match"] = guardado["etag"]
            if guardado.get("last_modified"):
                cabecalhos["If-Modified-Since"] = guardado["last_modified"]

        self._ultima_consulta[url] = agora
        try:
            resposta = await self._cliente.get(url, headers=cabecalhos)
        except httpx2.HTTPError as erro:
            raise ErroFonte(
                f"sem resposta de {httpx2.URL(url).host}: {type(erro).__name__}"
            ) from erro

        obtido_em = datetime.now(UTC)
        if resposta.status_code == 304 and guardado:
            guardado["obtido_em"] = obtido_em.isoformat()
            self._gravar_cache(url, guardado)
            return Resposta(guardado["dados"], obtido_em, True)
        if resposta.status_code != 200:
            raise ErroFonte(f"{httpx2.URL(url).host} respondeu HTTP {resposta.status_code}")
        try:
            dados = resposta.text if texto else resposta.json()
        except ValueError as erro:
            raise ErroFonte(f"{httpx2.URL(url).host} não devolveu JSON válido") from erro

        if guardar:
            self._gravar_cache(
                url,
                {
                    "url": url,
                    "obtido_em": obtido_em.isoformat(),
                    "etag": resposta.headers.get("ETag"),
                    "last_modified": resposta.headers.get("Last-Modified"),
                    "dados": dados,
                },
            )
        return Resposta(dados, obtido_em, False)
