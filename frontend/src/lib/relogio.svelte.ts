// SPDX-License-Identifier: GPL-3.0-or-later
// Relógio que avança a cada segundo, corrigido pelo horário do servidor.

import { tempoReal } from './tempoReal.svelte';

class Relogio {
  #local = $state(Date.now());
  agora = $derived(new Date(this.#local + tempoReal.desvioRelogio));

  constructor() {
    setInterval(() => (this.#local = Date.now()), 1000);
  }
}

export const relogio = new Relogio();
