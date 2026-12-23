# SPDX-License-Identifier: GPL-3.0-or-later
"""Configuração do HamStation Hub.

Há duas camadas:

* ``Settings``: parâmetros do servidor, lidos de variáveis de ambiente e do
  arquivo ``.env`` (prefixo ``HAMSTATION_``). Segredos ficam aqui e nunca saem do
  servidor.
* ``StationConfig``: o cadastro único da estação (seção 20 do Prompt Mestre),
  salvo em ``<data_dir>/estacao.json`` com gravação atômica.
"""

from __future__ import annotations

import ipaddress
import json
from enum import StrEnum
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from hamstation.core.arquivos import gravar_atomico

NOME_ARQUIVO_ESTACAO = "estacao.json"

# Build do frontend dentro do repositório (frontend/dist). No Raspberry Pi, o
# serviço instalado por deploy/linux/instalar.sh define HAMSTATION_FRONTEND_DIR (ADR 0010).
FRONTEND_DIR_PADRAO = Path(__file__).resolve().parents[3] / "frontend" / "dist"


class NivelLog(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class Settings(BaseSettings):
    """Parâmetros do servidor. Valores padrão seguros (seção 21)."""

    model_config = SettingsConfigDict(
        env_prefix="HAMSTATION_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    log_level: NivelLog = NivelLog.INFO
    data_dir: Path = Path("data")
    log_dir: Path = Path("logs")
    demo: bool = False
    frontend_dir: Path = FRONTEND_DIR_PADRAO
    # Luz de fundo das telas no Linux (no Pi 5, a tela DSI de 7" aparece aqui).
    backlight_dir: Path = Path("/sys/class/backlight")
    # Endereço do NOAA SWPC; trocar só para testes ou um espelho.
    noaa_url: str = "https://services.swpc.noaa.gov"
    # Condição das bandas (N0NBH); trocar só para testes.
    hamqsl_url: str = "https://www.hamqsl.com"
    #: DX Cluster (telnet). O login usa o indicativo do cadastro da estação.
    dxcluster_host: str = "dxc.ve7cc.net"
    dxcluster_porta: int = Field(default=23, ge=1, le=65535)
    dxcluster_ativo: bool = True
    #: Comandos enviados ao cluster após o login, separados por ";" (por exemplo,
    #: para ligar os spots de skimmer/RBN; cada cluster tem os seus).
    dxcluster_comandos: str = ""
    #: Spots de skimmer de outros continentes também (o volume é muito maior).
    dx_skimmers_todos_continentes: bool = False
    #: País e continente de cada indicativo: cty.dat de AD1C (country-files.com).
    cty_url: str = "https://www.country-files.com/cty/cty.dat"
    #: Tempo local e previsão (Open-Meteo); trocar só para testes.
    openmeteo_url: str = "https://api.open-meteo.com"
    #: Busca de cidade do assistente de primeira configuração (Open-Meteo Geocoding).
    geocodificacao_url: str = "https://geocoding-api.open-meteo.com"
    #: Avisos meteorológicos oficiais (INMET); trocar só para testes.
    inmet_url: str = "https://apiprevmet3.inmet.gov.br"
    #: Elementos orbitais dos satélites (CelesTrak); trocar só para testes.
    celestrak_url: str = "https://celestrak.org"
    #: Frequências dos satélites (SatNOGS DB); trocar só para testes.
    satnogs_url: str = "https://db.satnogs.org"
    #: Últimos ouvidos da BrandMeister (só leitura); desligue para não conectar.
    brandmeister_ativo: bool = True
    #: Endereço do Socket.IO de últimos ouvidos e da API; trocar só para testes.
    brandmeister_lh_url: str = (
        "wss://api.brandmeister.network/lh/socket.io/?EIO=4&transport=websocket"
    )
    brandmeister_api_url: str = "https://api.brandmeister.network"
    #: APRS-IS (só recepção, filtro de raio em volta do grid); desligue para não conectar.
    aprs_ativo: bool = True
    aprs_host: str = "rotate.aprs2.net"
    aprs_porta: int = Field(default=14580, ge=1, le=65535)
    #: Painel do hotspot MMDVM (só leitura do log e da configuração do MMDVMHost).
    mmdvm_ativo: bool = True
    #: Arquivo de configuração do MMDVMHost; vazio = procurar nos lugares de costume
    #: (/etc/mmdvmhost do Pi-Star e do WPSD, /etc/MMDVM.ini, /opt/MMDVMHost/MMDVM.ini).
    mmdvm_ini: Path | None = None
    #: Pasta do log do MMDVMHost; vazio = a do arquivo de configuração ou /var/log/pi-star.
    mmdvm_log_dir: Path | None = None
    #: Início do nome do arquivo de log (FileRoot); vazio = o da configuração ou "MMDVM".
    mmdvm_log_prefixo: str | None = None
    #: Serviços systemd do hotspot mostrados no painel (o primeiro é o que transmite).
    mmdvm_servicos: str = (
        "mmdvmhost,dmrgateway,ysfgateway,dgidgateway,p25gateway,nxdngateway,ircddbgateway"
    )
    #: Redes de onde se aceitam login e comandos que afetam a transmissão (seção 16.1).
    #: Acesso pela internet exige VPN e decisão explícita do operador.
    rede_local: str = (
        "127.0.0.0/8,::1/128,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,169.254.0.0/16,"
        "fc00::/7,fe80::/10"
    )
    #: Nomes extras aceitos no cabeçalho Host (separados por vírgula), além de IPs,
    #: localhost e o nome desta máquina. Proteção contra DNS rebinding (ADR 0006).
    hosts_permitidos: str = ""
    #: Dias que a auditoria guarda cada linha (usuário e IP; LGPD, ADR 0009).
    #: 0 guarda para sempre; abaixo de 30 não é aceito, para não apagar por engano.
    auditoria_dias: int = Field(default=365, ge=0)

    @field_validator("rede_local")
    @classmethod
    def _redes_validas(cls, valor: str) -> str:
        for rede in valor.split(","):
            if rede.strip():
                ipaddress.ip_network(rede.strip(), strict=False)
        return valor

    @field_validator("auditoria_dias")
    @classmethod
    def _retencao_minima(cls, valor: int) -> int:
        if 0 < valor < 30:
            raise ValueError("a auditoria guarda pelo menos 30 dias (ou 0 para guardar sempre)")
        return valor

    @field_validator("host")
    @classmethod
    def _host_e_ip_valido(cls, valor: str) -> str:
        if valor != "localhost":
            ipaddress.ip_address(valor)
        return valor

    @field_validator("mmdvm_ini", "mmdvm_log_dir", "mmdvm_log_prefixo", mode="before")
    @classmethod
    def _vazio_vira_none(cls, valor: object) -> object:
        return None if valor == "" else valor


class StationConfig(BaseModel):
    """Cadastro único da estação.

    Campos que o operador ainda não informou ficam vazios (``None``): o sistema
    nunca inventa operador, indicativo, cidade, DMR ID, grid locator, classe de
    licença ou modelo de rádio. Sem ``estacao.json``, a estação está "não
    configurada" e o assistente de primeira configuração aparece na tela (R13).
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    operador: str | None = Field(default=None, min_length=2, max_length=60)
    indicativo: str | None = Field(default=None, min_length=3, max_length=10)
    cidade: str | None = Field(default=None, max_length=80)
    estado: str | None = None
    pais: str = "Brasil"
    fuso_horario: str = "America/Sao_Paulo"
    grid_locator: str | None = Field(default=None, pattern=r"^[A-Ra-r]{2}\d{2}([A-Xa-x]{2})?$")
    dmr_id: int | None = Field(default=None, ge=1, le=99_999_999)
    classe_licenca: str | None = Field(default=None, pattern=r"^[ABC]$")

    @field_validator("indicativo")
    @classmethod
    def _indicativo_maiusculo(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        valor = valor.upper()
        if not valor.isalnum():
            raise ValueError("o indicativo deve ter apenas letras e números")
        return valor

    @field_validator("fuso_horario")
    @classmethod
    def _fuso_existe(cls, valor: str) -> str:
        try:
            ZoneInfo(valor)
        except (ZoneInfoNotFoundError, ValueError) as erro:
            raise ValueError(f"fuso horário desconhecido: {valor}") from erro
        return valor


def estacao_configurada(data_dir: Path) -> bool:
    """A estação já passou pela primeira configuração (existe ``estacao.json``)?"""
    return (Path(data_dir) / NOME_ARQUIVO_ESTACAO).is_file()


def carregar_estacao(data_dir: Path) -> StationConfig:
    """Lê o cadastro da estação; se ainda não existir, devolve um cadastro vazio."""
    caminho = Path(data_dir) / NOME_ARQUIVO_ESTACAO
    if not caminho.exists():
        return StationConfig()
    return StationConfig.model_validate_json(caminho.read_text(encoding="utf-8"))


def salvar_estacao(data_dir: Path, estacao: StationConfig) -> None:
    """Salva o cadastro da estação com gravação atômica."""
    conteudo = json.dumps(estacao.model_dump(mode="json"), ensure_ascii=False, indent=2)
    gravar_atomico(Path(data_dir) / NOME_ARQUIVO_ESTACAO, conteudo + "\n")
