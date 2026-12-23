// SPDX-License-Identifier: GPL-3.0-or-later
// Avisos rápidos (toasts) que somem sozinhos.

export type TipoAviso = 'info' | 'ok' | 'atencao' | 'erro';

export interface Aviso {
  id: number;
  texto: string;
  tipo: TipoAviso;
}

class Avisos {
  lista = $state<Aviso[]>([]);
  #proximo = 1;

  mostrar(texto: string, tipo: TipoAviso = 'info', duracaoMs = 3500) {
    const id = this.#proximo++;
    this.lista.push({ id, texto, tipo });
    setTimeout(() => this.fechar(id), duracaoMs);
  }

  fechar(id: number) {
    this.lista = this.lista.filter((a) => a.id !== id);
  }
}

export const avisos = new Avisos();
