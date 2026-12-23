# SPDX-License-Identifier: GPL-3.0-or-later
"""Estado do hotspot montado a partir dos eventos do log do MMDVMHost.

Guarda o que está acontecendo agora em cada canal (os dois slots do DMR e os
outros modos), as últimas transmissões com a qualidade de cada uma e o resumo
do dia. Tudo vem do log: nada é presumido (seção 16.1, "estado real").
"""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, tzinfo
from typing import Any

from hamstation.modules.mmdvm.linhas import Evento

MAXIMO_HISTORICO = 100
#: Sem a linha de fim nesse tempo (o MMDVMHost corta em 180 s), a transmissão é encerrada.
SEM_FIM_S = 240

#: Limites da classificação (bom abaixo do 1º, regular abaixo do 2º, ruim a partir dele).
LIMITES_BER = (1.0, 3.0)
LIMITES_PERDA = (1.0, 5.0)
#: Assistente de offset: quantas chamadas de RF olhar e a partir de que BER médio sugerir.
OFFSET_AMOSTRAS = 5
OFFSET_BER_ALTO = 1.5


def classificar(ber_pct: float | None, perda_pct: float | None) -> str | None:
    """bom, regular ou ruim, pela pior das duas medidas; ``None`` sem medidas."""
    notas = []
    for valor, (bom, regular) in ((ber_pct, LIMITES_BER), (perda_pct, LIMITES_PERDA)):
        if valor is not None:
            notas.append(0 if valor < bom else 1 if valor < regular else 2)
    if not notas:
        return None
    return ("bom", "regular", "ruim")[max(notas)]


@dataclass
class Transmissao:
    id: int
    canal: str
    modo: str
    slot: int | None
    origem: str | None
    de: str | None
    para: str | None
    grupo: bool
    via: str | None
    inicio: datetime
    fim: datetime | None = None
    duracao_s: float | None = None
    ber_pct: float | None = None
    perda_pct: float | None = None
    rssi_dbm: int | None = None
    #: no_ar, ok, perdida, esgotado, sem_fim ou rejeitado
    resultado: str = "no_ar"
    qualidade: str | None = None

    def como_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["inicio"] = self.inicio.isoformat()
        d["fim"] = self.fim.isoformat() if self.fim else None
        return d


@dataclass
class Dia:
    data: str
    transmissoes: int = 0
    rf: int = 0
    rede: int = 0
    segundos: float = 0.0
    indicativos: set[str] = field(default_factory=set)
    _ber_soma: float = 0.0
    _ber_n: int = 0

    def contar(self, t: Transmissao) -> None:
        self.transmissoes += 1
        if t.origem == "rf":
            self.rf += 1
        else:
            self.rede += 1
        self.segundos += t.duracao_s or 0.0
        if t.de:
            self.indicativos.add(t.de)
        if t.origem == "rf" and t.ber_pct is not None:
            self._ber_soma += t.ber_pct
            self._ber_n += 1

    def como_dict(self) -> dict[str, Any]:
        return {
            "data": self.data,
            "transmissoes": self.transmissoes,
            "rf": self.rf,
            "rede": self.rede,
            "minutos": round(self.segundos / 60, 1),
            "indicativos": len(self.indicativos),
            "ber_medio_rf": round(self._ber_soma / self._ber_n, 2) if self._ber_n else None,
        }


class Painel:
    def __init__(self, fuso: tzinfo) -> None:
        self.fuso = fuso
        self.no_ar: dict[str, Transmissao] = {}
        self.historico: deque[Transmissao] = deque(maxlen=MAXIMO_HISTORICO)
        self.dia: Dia | None = None
        self.firmware: str | None = None
        self.versao_host: str | None = None
        self.partida: datetime | None = None
        self.parado_em: datetime | None = None
        self.ultima_linha: datetime | None = None
        self._seq = 0

    # Eventos ---------------------------------------------------------------

    def _nova(self, e: Evento, inicio: datetime) -> Transmissao:
        self._seq += 1
        return Transmissao(
            id=self._seq,
            canal=e.canal or "",
            modo=e.modo or "",
            slot=e.slot,
            origem=e.origem,
            de=e.de,
            para=e.para,
            grupo=e.grupo,
            via=e.via,
            inicio=inicio,
        )

    def _encerrar(self, t: Transmissao, hora: datetime, resultado: str) -> None:
        t.fim = hora
        if t.duracao_s is None:
            t.duracao_s = round(max(0.0, (hora - t.inicio).total_seconds()), 1)
        t.resultado = resultado
        t.qualidade = classificar(t.ber_pct, t.perda_pct)
        self.no_ar.pop(t.canal, None)
        self.historico.appendleft(t)
        if resultado != "rejeitado":
            self._dia(hora).contar(t)

    def _dia(self, hora: datetime) -> Dia:
        data = hora.astimezone(self.fuso).date().isoformat()
        if self.dia is None or self.dia.data != data:
            self.dia = Dia(data)
        return self.dia

    def aplicar(self, e: Evento) -> bool:
        """Atualiza o estado; devolve ``True`` se algo visível mudou."""
        self.ultima_linha = e.hora
        if e.tipo == "partida":
            self.versao_host, self.partida, self.parado_em = e.texto, e.hora, None
            return True
        if e.tipo == "parada":
            self.parado_em = e.hora
            for t in list(self.no_ar.values()):
                self._encerrar(t, e.hora, "sem_fim")
            return True
        if e.tipo == "modem":
            self.firmware = e.texto
            return True
        canal = e.canal
        if canal is None:
            return False
        atual = self.no_ar.get(canal)
        if e.tipo == "inicio":
            # "late entry" e o cabeçalho repetido da mesma chamada não abrem outra.
            if atual and (atual.de, atual.para, atual.origem) == (e.de, e.para, e.origem):
                return False
            if atual:
                self._encerrar(atual, e.hora, "sem_fim")
            self.no_ar[canal] = self._nova(e, e.hora)
            return True
        if e.tipo in ("fim", "perdida"):
            if atual is None or (e.de is not None and (atual.de, atual.para) != (e.de, e.para)):
                if e.de is None:
                    return False
                if atual:
                    self._encerrar(atual, e.hora, "sem_fim")
                atual = self._nova(e, e.hora - timedelta(seconds=e.duracao_s or 0))
            for campo in ("duracao_s", "ber_pct", "perda_pct", "rssi_dbm"):
                valor = getattr(e, campo)
                if valor is not None:
                    setattr(atual, campo, valor)
            self._encerrar(atual, e.hora, "ok" if e.tipo == "fim" else "perdida")
            return True
        if e.tipo == "esgotado":
            if atual:
                self._encerrar(atual, e.hora, "esgotado")
                return True
            return False
        if e.tipo == "rejeitado":
            t = self._nova(e, e.hora)
            self._encerrar(t, e.hora, "rejeitado")
            return True
        return False

    def expirar(self, agora: datetime) -> bool:
        """Encerra transmissões que ficaram sem a linha de fim."""
        limite = agora - timedelta(seconds=SEM_FIM_S)
        velhas = [t for t in self.no_ar.values() if t.inicio < limite]
        for t in velhas:
            self._encerrar(t, t.inicio + timedelta(seconds=SEM_FIM_S), "sem_fim")
        return bool(velhas)

    def assistente_offset(self) -> dict[str, Any]:
        """Sugestão de ajuste do RXOffset pelo BER das chamadas de RF (só lê e sugere).

        O BER de RF alto e constante, com bom sinal, costuma indicar a frequência
        de recepção da placa um pouco deslocada. O log não diz para que lado,
        então a sugestão é ajustar em passos pequenos e comparar. Aplicar a
        mudança segue as salvaguardas da seção 16.
        """
        rf = [
            t
            for t in self.historico
            if t.origem == "rf"
            and t.ber_pct is not None
            and t.resultado == "ok"
            and (t.duracao_s or 0) >= 2
        ][:20]
        ber = round(sum(t.ber_pct or 0 for t in rf) / len(rf), 2) if rf else None
        if len(rf) < OFFSET_AMOSTRAS:
            texto = (
                f"Faça pelo menos {OFFSET_AMOSTRAS} chamadas pelo rádio para o hotspot "
                f"(tem {len(rf)}) e o assistente avalia a recepção."
            )
            situacao = "poucas_amostras"
        elif ber is not None and ber >= OFFSET_BER_ALTO:
            texto = (
                f"BER médio de RF em {ber:.1f} %: a recepção pode estar fora de sintonia. "
                "Ajuste o RXOffset em passos de 50 Hz para um lado, faça chamadas e compare; "
                "se piorar, vá para o outro lado. Pare quando o BER ficar abaixo de 1 %."
            )
            situacao = "ajustar"
        else:
            texto = f"BER médio de RF em {ber:.1f} %: a recepção está boa, não mexa no offset."
            situacao = "bom"
        return {"amostras": len(rf), "ber_medio": ber, "situacao": situacao, "texto": texto}

    # Saída -----------------------------------------------------------------

    def resumo(self, agora: datetime) -> dict[str, Any]:
        hoje = agora.astimezone(self.fuso).date().isoformat()
        dia = self.dia if self.dia and self.dia.data == hoje else None
        return {
            "no_ar": {c: t.como_dict() for c, t in sorted(self.no_ar.items())},
            "ultimas": [t.como_dict() for t in self.historico],
            "dia": dia.como_dict() if dia else None,
            "firmware": self.firmware,
            "versao_host": self.versao_host,
            "partida": self.partida.isoformat() if self.partida else None,
            "parado_em": self.parado_em.isoformat() if self.parado_em else None,
            "ultima_linha": self.ultima_linha.isoformat() if self.ultima_linha else None,
            "offset": self.assistente_offset(),
        }
