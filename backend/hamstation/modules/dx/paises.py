# SPDX-License-Identifier: GPL-3.0-or-later
"""País (entidade DXCC), continente e zonas de cada indicativo.

Usa o arquivo cty.dat mantido por Jim Reisert, AD1C (Amateur Radio Country
Files, https://www.country-files.com), baixado pela própria estação e
guardado em cache. O arquivo não é distribuído com o HamStation Hub.

Formato de cada entidade no cty.dat:

    Brazil:  11:  15:  SA:  -10.00:  53.00:  3.0:  PY:
        PP,PQ,PR,PS,PT,PU,PV,PW,PX,PY,ZV,ZW,ZX,ZY,ZZ,=PY0ABC(13)[...];

Campos: nome, zona CQ, zona ITU, continente, latitude, longitude (positiva
para oeste), fuso e prefixo principal (com ``*`` quando a entidade só vale
para o WAE). Cada prefixo pode trazer exceções: (zona CQ), [zona ITU],
<lat/lon>, {continente} e ~fuso~. ``=`` marca um indicativo exato.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

CONTINENTES = ("AF", "AN", "AS", "EU", "NA", "OC", "SA")
NOMES_CONTINENTES = {
    "AF": "África",
    "AN": "Antártida",
    "AS": "Ásia",
    "EU": "Europa",
    "NA": "América do Norte",
    "OC": "Oceania",
    "SA": "América do Sul",
}

#: Sufixos que não mudam a entidade (portátil, móvel, potência baixa...).
SUFIXOS_IGNORADOS = {"P", "M", "QRP", "QRPP", "A", "B", "LH", "J", "R", "T"}
#: Móvel marítimo ou aéreo: fora de qualquer entidade.
SUFIXOS_SEM_ENTIDADE = {"MM", "AM"}

EXCECAO = re.compile(r"\((\d+)\)|\[(\d+)\]|<([-\d.]+)/([-\d.]+)>|\{(\w\w)\}|~([-\d.]+)~")
INDICATIVO_VALIDO = re.compile(r"^[A-Z0-9/]{2,20}$")


class ErroCty(ValueError):
    pass


@dataclass(frozen=True)
class Entidade:
    nome: str
    prefixo: str
    continente: str
    zona_cq: int
    zona_itu: int
    lat: float
    lon: float


class Paises:
    def __init__(self) -> None:
        self.prefixos: dict[str, Entidade] = {}
        self.exatos: dict[str, Entidade] = {}
        self._maior_prefixo = 0

    @property
    def versao(self) -> str | None:
        """Versão do arquivo: o cty.dat traz um indicativo fictício =VERaaaammdd."""
        datas = [c[3:] for c in self.exatos if re.fullmatch(r"VER\d{8}", c)]
        return max(datas) if datas else None

    def __len__(self) -> int:
        """Quantas entidades DXCC o arquivo trouxe (340 no cty.dat atual)."""
        return len({e.nome for e in (*self.prefixos.values(), *self.exatos.values())})

    def nomes(self) -> list[str]:
        """Nomes das entidades, em ordem alfabética."""
        entidades = (*self.prefixos.values(), *self.exatos.values())
        return sorted({e.nome for e in entidades}, key=str.casefold)

    @classmethod
    def ler(cls, texto: str) -> Paises:
        paises = cls()
        for bloco in texto.split(";"):
            bloco = bloco.strip()
            if not bloco:
                continue
            cabecalho, _, lista = bloco.partition("\n")
            campos = [c.strip() for c in cabecalho.split(":")]
            if len(campos) < 8 or not campos[7]:
                raise ErroCty(f"entidade mal formada: {cabecalho[:60]!r}")
            try:
                base = Entidade(
                    nome=campos[0],
                    prefixo=campos[7].lstrip("*"),
                    continente=campos[3],
                    zona_cq=int(campos[1]),
                    zona_itu=int(campos[2]),
                    lat=float(campos[4]),
                    lon=-float(campos[5]),
                )
            except ValueError as erro:
                raise ErroCty(f"números inválidos em {campos[0]!r}") from erro
            if base.continente not in CONTINENTES:
                raise ErroCty(f"continente desconhecido em {campos[0]!r}")
            if campos[7].startswith("*"):
                continue  # entidades só do WAE (por exemplo, Sicília) ficam fora do DXCC
            for item in lista.replace("\n", "").split(","):
                item = item.strip()
                if item:
                    paises._adicionar(item, base)
        if not paises.prefixos:
            raise ErroCty("nenhuma entidade no arquivo")
        return paises

    def _adicionar(self, item: str, base: Entidade) -> None:
        nucleo = EXCECAO.sub("", item).strip()
        entidade = base
        for cq, itu, lat, lon, cont, _fuso in EXCECAO.findall(item):
            if cq:
                entidade = replace(entidade, zona_cq=int(cq))
            if itu:
                entidade = replace(entidade, zona_itu=int(itu))
            if lat:
                entidade = replace(entidade, lat=float(lat), lon=-float(lon))
            if cont and cont in CONTINENTES:
                entidade = replace(entidade, continente=cont)
        if nucleo.startswith("="):
            self.exatos[nucleo[1:].upper()] = entidade
        elif nucleo:
            self.prefixos[nucleo.upper()] = entidade
            self._maior_prefixo = max(self._maior_prefixo, len(nucleo))

    def _por_prefixo(self, texto: str) -> Entidade | None:
        for tamanho in range(min(len(texto), self._maior_prefixo), 0, -1):
            entidade = self.prefixos.get(texto[:tamanho])
            if entidade:
                return entidade
        return None

    def procurar(self, indicativo: str) -> Entidade | None:
        """Entidade do indicativo, considerando /P, /MM, KH6/W1AW, W1AW/4 etc."""
        call = indicativo.strip().upper()
        if not INDICATIVO_VALIDO.match(call):
            return None
        if call in self.exatos:
            return self.exatos[call]
        partes = [p for p in call.split("/") if p]
        if any(p in SUFIXOS_SEM_ENTIDADE for p in partes[1:]):
            return None
        partes = [p for i, p in enumerate(partes) if i == 0 or p not in SUFIXOS_IGNORADOS]
        if len(partes) >= 2:
            a, b = partes[0], partes[1]
            if len(b) == 1 and b.isdigit():
                # W1AW/4: mesma entidade, outra área de chamada.
                trocado = re.sub(r"\d", b, a, count=1) if re.search(r"\d", a) else a
                return self._por_prefixo(trocado) or self._por_prefixo(a)
            # O prefixo é a parte mais curta (KH6/W1AW ou W1AW/KH6).
            prefixo = a if len(a) <= len(b) else b
            return self.exatos.get(prefixo) or self._por_prefixo(prefixo)
        return self._por_prefixo(partes[0]) if partes else None
