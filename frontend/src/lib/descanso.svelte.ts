// SPDX-License-Identifier: GPL-3.0-or-later
// Descanso de tela: depois de alguns minutos sem toque, mostra só o relógio e
// os índices principais em baixo brilho. Um toque volta à tela normal.

import { preferencias } from './preferencias.svelte';

class Descanso {
  ativo = $state(false);
  #ultimaAtividade = Date.now();

  iniciar() {
    const atividade = () => {
      this.#ultimaAtividade = Date.now();
    };
    for (const evento of ['pointerdown', 'keydown', 'wheel', 'touchstart']) {
      window.addEventListener(evento, atividade, { passive: true, capture: true });
    }
    setInterval(() => this.#verificar(), 5000);
  }

  #verificar() {
    const minutos = preferencias.descansoMin;
    if (!this.ativo && minutos > 0 && Date.now() - this.#ultimaAtividade >= minutos * 60000) {
      this.ativo = true;
    }
  }

  descansar() {
    this.ativo = true;
  }

  acordar() {
    this.#ultimaAtividade = Date.now();
    this.ativo = false;
  }
}

export const descanso = new Descanso();
