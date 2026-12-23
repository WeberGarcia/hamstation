# SPDX-License-Identifier: GPL-3.0-or-later
"""Controle de acesso (seção 16.2 do Prompt Mestre).

Perfis:

* **visitante**: quem não entrou. Vê os painéis públicos, só leitura.
* **operador**: entrou com usuário e senha; leitura, incluindo a auditoria.
* **administrador**: configura o hotspot e a transmissão.

Senhas só como hash scrypt (biblioteca padrão do Python, resistente a força
bruta por exigir memória). A sessão é um token aleatório num cookie
``HttpOnly`` e ``SameSite=Strict``; o banco guarda só o hash dele. Cada
sessão tem um token CSRF que o navegador manda no cabeçalho ``X-CSRF-Token``
em todo pedido que muda algo. Sessões expiram por inatividade e por idade.

Comandos que afetam a transmissão só são aceitos da rede local configurada
(seção 16.1). O endereço de origem é o da conexão: cabeçalhos como
``X-Forwarded-For`` são ignorados, porque qualquer um pode forjá-los.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import sessionmaker

from hamstation.core.modelos import SessaoLogin, Usuario

PERFIS = ("operador", "administrador")
NIVEL = {"visitante": 0, "operador": 1, "administrador": 2}
SENHA_MINIMA = 10
#: Parâmetros do scrypt: 2^15 * 8 * 128 bytes = 32 MiB por verificação (cabe no Pi).
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**15, 8, 1
SESSAO_INATIVA = timedelta(hours=2)
SESSAO_MAXIMA = timedelta(hours=12)
#: Tentativas de login erradas por endereço antes de bloquear, e por quanto tempo.
TENTATIVAS_MAXIMAS = 5
BLOQUEIO = timedelta(minutes=15)

REDES_LOCAIS_PADRAO = (
    "127.0.0.0/8,::1/128,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,169.254.0.0/16,fc00::/7,fe80::/10"
)


class ErroAcesso(Exception):
    """Pedido recusado; ``motivo`` é o texto para o usuário e a auditoria."""

    def __init__(self, motivo: str, status: int = 403) -> None:
        super().__init__(motivo)
        self.motivo = motivo
        self.status = status


def _b64(dados: bytes) -> str:
    return base64.b64encode(dados).decode("ascii")


def hash_senha(senha: str) -> str:
    sal = secrets.token_bytes(16)
    chave = hashlib.scrypt(
        senha.encode("utf-8"),
        salt=sal,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        maxmem=64 * 1024 * 1024,
        dklen=32,
    )
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64(sal)}${_b64(chave)}"


def verificar_senha(senha: str, guardado: str) -> bool:
    try:
        nome, n, r, p, sal, chave = guardado.split("$")
        if nome != "scrypt":
            return False
        calculada = hashlib.scrypt(
            senha.encode("utf-8"),
            salt=base64.b64decode(sal),
            n=int(n),
            r=int(r),
            p=int(p),
            maxmem=64 * 1024 * 1024,
            dklen=32,
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(calculada, base64.b64decode(chave))


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def redes(texto: str) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    return [ipaddress.ip_network(r.strip(), strict=False) for r in texto.split(",") if r.strip()]


def _ip(endereco: str | None) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        ip = ipaddress.ip_address(endereco or "")
    except ValueError:
        return None
    # IPv4 dentro de IPv6 (::ffff:192.168.0.10) conta como IPv4.
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        return ip.ipv4_mapped
    return ip


def eh_loopback(endereco: str | None) -> bool:
    """A própria estação (o navegador da tela de 7" ou o PC onde roda)."""
    ip = _ip(endereco)
    return ip is not None and ip.is_loopback


@dataclass(frozen=True)
class SessaoAtiva:
    usuario: str
    perfil: str
    csrf: str
    expira_em: datetime

    def pode(self, perfil: str) -> bool:
        return NIVEL[self.perfil] >= NIVEL[perfil]


@dataclass(frozen=True)
class NovaSessao:
    token: str
    sessao: SessaoAtiva


class Acesso:
    def __init__(
        self,
        sessoes: sessionmaker,
        redes_locais: str = REDES_LOCAIS_PADRAO,
        relogio: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.sessoes = sessoes
        self.redes_locais = redes(redes_locais)
        self.relogio = relogio
        self._falhas: dict[str, list[datetime]] = {}

    # Rede --------------------------------------------------------------------

    def eh_local(self, endereco: str | None) -> bool:
        ip = _ip(endereco)
        return ip is not None and any(ip in rede for rede in self.redes_locais)

    # Usuários ----------------------------------------------------------------

    def existe_administrador(self) -> bool:
        with self.sessoes() as s:
            return (
                s.scalar(select(Usuario.id).where(Usuario.perfil == "administrador", Usuario.ativo))
                is not None
            )

    def criar_usuario(self, nome: str, senha: str, perfil: str) -> None:
        nome = nome.strip()
        if perfil not in PERFIS:
            raise ErroAcesso("perfil desconhecido", 422)
        if not (3 <= len(nome) <= 40) or not nome.replace(".", "").replace("-", "").isalnum():
            raise ErroAcesso("o nome deve ter de 3 a 40 letras ou números", 422)
        if len(senha) < SENHA_MINIMA:
            raise ErroAcesso(f"a senha precisa de pelo menos {SENHA_MINIMA} caracteres", 422)
        if senha.lower() == nome.lower():
            raise ErroAcesso("a senha não pode ser igual ao nome", 422)
        with self.sessoes.begin() as s:
            if s.scalar(select(Usuario.id).where(Usuario.nome == nome)) is not None:
                raise ErroAcesso("já existe um usuário com esse nome", 409)
            s.add(Usuario(nome=nome, perfil=perfil, senha_hash=hash_senha(senha)))

    def listar_usuarios(self) -> list[dict[str, object]]:
        with self.sessoes() as s:
            return [
                {
                    "nome": u.nome,
                    "perfil": u.perfil,
                    "ativo": u.ativo,
                    "criado_em": u.criado_em.isoformat(),
                }
                for u in s.scalars(select(Usuario).order_by(Usuario.nome))
            ]

    def desativar(self, nome: str) -> None:
        with self.sessoes.begin() as s:
            usuario = s.scalar(select(Usuario).where(Usuario.nome == nome))
            if usuario is None:
                raise ErroAcesso("usuário não encontrado", 404)
            if usuario.perfil == "administrador" and usuario.ativo:
                outros = s.scalar(
                    select(Usuario.id).where(
                        Usuario.perfil == "administrador", Usuario.ativo, Usuario.id != usuario.id
                    )
                )
                if outros is None:
                    raise ErroAcesso("não dá para desativar o único administrador", 409)
            usuario.ativo = False
            s.execute(delete(SessaoLogin).where(SessaoLogin.usuario_id == usuario.id))

    # Sessões -----------------------------------------------------------------

    def _bloqueado(self, origem: str, agora: datetime) -> bool:
        recentes = [t for t in self._falhas.get(origem, []) if agora - t < BLOQUEIO]
        self._falhas[origem] = recentes
        return len(recentes) >= TENTATIVAS_MAXIMAS

    def entrar(self, nome: str, senha: str, origem: str) -> NovaSessao:
        agora = self.relogio()
        if self._bloqueado(origem, agora):
            raise ErroAcesso("muitas tentativas erradas; espere 15 minutos", 429)
        with self.sessoes.begin() as s:
            usuario = s.scalar(select(Usuario).where(Usuario.nome == nome.strip(), Usuario.ativo))
            # Verifica a senha mesmo sem usuário, para o tempo de resposta não revelar quem existe.
            guardado = usuario.senha_hash if usuario else hash_senha(secrets.token_hex(8))
            if not verificar_senha(senha, guardado) or usuario is None:
                self._falhas.setdefault(origem, []).append(agora)
                raise ErroAcesso("usuário ou senha incorretos", 401)
            self._falhas.pop(origem, None)
            token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            expira = agora + SESSAO_MAXIMA
            s.add(
                SessaoLogin(
                    token_hash=_hash_token(token),
                    usuario_id=usuario.id,
                    csrf=csrf,
                    origem=origem,
                    criado_em=agora,
                    ultimo_uso=agora,
                    expira_em=expira,
                )
            )
            return NovaSessao(token, SessaoAtiva(usuario.nome, usuario.perfil, csrf, expira))

    def sessao(self, token: str | None) -> SessaoAtiva | None:
        if not token:
            return None
        agora = self.relogio()
        with self.sessoes.begin() as s:
            linha = s.scalar(
                select(SessaoLogin).where(SessaoLogin.token_hash == _hash_token(token))
            )
            if linha is None:
                return None
            usuario = s.get(Usuario, linha.usuario_id)
            if (
                usuario is None
                or not usuario.ativo
                or agora >= linha.expira_em
                or agora - linha.ultimo_uso > SESSAO_INATIVA
            ):
                s.delete(linha)
                return None
            linha.ultimo_uso = agora
            return SessaoAtiva(usuario.nome, usuario.perfil, linha.csrf, linha.expira_em)

    def sair(self, token: str | None) -> None:
        if token:
            with self.sessoes.begin() as s:
                s.execute(delete(SessaoLogin).where(SessaoLogin.token_hash == _hash_token(token)))
