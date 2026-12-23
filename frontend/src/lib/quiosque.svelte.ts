// SPDX-License-Identifier: GPL-3.0-or-later
// Modo quiosque (Fase 7a): a tela de 7" abre o painel com `?quiosque=1`.
// Nesse modo o cursor some e o teclado na tela aparece nos campos de texto.

import { preferencias } from "./preferencias.svelte";

class Quiosque {
  /** A página foi aberta pelo navegador do quiosque. */
  ativo = $state(false);
  #soToque = false;

  iniciar() {
    this.ativo = new URLSearchParams(location.search).has("quiosque");
    this.#soToque =
      matchMedia("(pointer: coarse)").matches &&
      !matchMedia("(hover: hover)").matches;
    document.documentElement.classList.toggle("quiosque", this.ativo);
  }

  /** O teclado na tela vale aqui? */
  get teclado(): boolean {
    const p = preferencias.tecladoTela;
    if (p === "sempre") return true;
    if (p === "nunca") return false;
    return this.ativo || this.#soToque;
  }
}

export const quiosque = new Quiosque();
