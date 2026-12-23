// SPDX-License-Identifier: GPL-3.0-or-later
// Conexão WebSocket com o backend: reconecta sozinha e envia ping periódico.

import { esperaReconexao } from './formato';
import type { Mensagem } from './tipos';

export type EstadoConexao = 'conectando' | 'ao_vivo' | 'reconectando';

class TempoReal {
  estado = $state<EstadoConexao>('conectando');
  demo = $state(false);
  versao = $state('');
  topicos = $state<Record<string, Mensagem>>({});
  /** Diferença em ms entre o relógio do servidor e o do navegador. */
  desvioRelogio = $state(0);

  #ws: WebSocket | null = null;
  #ouvintes: { prefixo: string; fn: (m: Mensagem) => void }[] = [];
  #tentativa = 0;
  #ping: ReturnType<typeof setInterval> | undefined;

  iniciar(topicos = '*') {
    const protocolo = location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${protocolo}://${location.host}/ws?topicos=${encodeURIComponent(topicos)}`);
    this.#ws = ws;

    ws.onopen = () => {
      this.#tentativa = 0;
      this.estado = 'ao_vivo';
      this.#ping = setInterval(() => ws.send(JSON.stringify({ tipo: 'ping' })), 10000);
    };
    ws.onmessage = (evento) => {
      const msg = JSON.parse(evento.data);
      if (msg.tipo === 'ola') {
        this.demo = msg.demo;
        this.versao = msg.versao;
      } else if (msg.tipo === 'evento') {
        const { tipo: _tipo, ...mensagem } = msg;
        this.topicos[mensagem.topico] = mensagem as Mensagem;
        for (const o of this.#ouvintes) {
          if (mensagem.topico.startsWith(o.prefixo)) o.fn(mensagem as Mensagem);
        }
        if (mensagem.topico === 'system.status') {
          this.desvioRelogio = new Date(mensagem.obtido_em).getTime() - Date.now();
        }
      }
    };
    ws.onclose = () => {
      clearInterval(this.#ping);
      this.estado = 'reconectando';
      setTimeout(() => this.iniciar(topicos), esperaReconexao(this.#tentativa++));
    };
  }

  /** Chama `fn` a cada mensagem cujo tópico começa com `prefixo`. */
  ouvir(prefixo: string, fn: (m: Mensagem) => void) {
    this.#ouvintes.push({ prefixo, fn });
  }

  ultimo<D>(topico: string): Mensagem<D> | undefined {
    return this.topicos[topico] as Mensagem<D> | undefined;
  }
}

export const tempoReal = new TempoReal();
