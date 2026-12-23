// SPDX-License-Identifier: GPL-3.0-or-later
// Teclado na tela (Fase 7a): edição do texto de um campo, sem depender do
// teclado do sistema operacional. Funções puras, testadas no Vitest.

export interface Edicao {
  valor: string;
  /** Posição do cursor depois da edição. */
  cursor: number;
}

/** Põe `texto` no lugar da seleção [inicio, fim). */
export function inserir(
  valor: string,
  inicio: number,
  fim: number,
  texto: string,
): Edicao {
  const a = Math.max(0, Math.min(inicio, valor.length));
  const b = Math.max(a, Math.min(fim, valor.length));
  return {
    valor: valor.slice(0, a) + texto + valor.slice(b),
    cursor: a + texto.length,
  };
}

/** Apaga a seleção ou, sem seleção, o caractere antes do cursor. */
export function apagar(valor: string, inicio: number, fim: number): Edicao {
  if (fim > inicio) return inserir(valor, inicio, fim, "");
  if (inicio <= 0) return { valor, cursor: 0 };
  return {
    valor: valor.slice(0, inicio - 1) + valor.slice(inicio),
    cursor: inicio - 1,
  };
}

/** Tipos de campo que usam o teclado na tela. */
const TIPOS = new Set([
  "text",
  "password",
  "search",
  "email",
  "url",
  "tel",
  "number",
  "",
]);

export function usaTeclado(
  el: EventTarget | null,
): el is HTMLInputElement | HTMLTextAreaElement {
  if (
    typeof HTMLTextAreaElement !== "undefined" &&
    el instanceof HTMLTextAreaElement
  ) {
    return !el.readOnly && !el.disabled;
  }
  if (
    typeof HTMLInputElement === "undefined" ||
    !(el instanceof HTMLInputElement)
  )
    return false;
  return TIPOS.has(el.type) && !el.readOnly && !el.disabled;
}

/** Campos numéricos (frequência, brilho) abrem direto nos números. */
export function numerico(el: HTMLInputElement | HTMLTextAreaElement): boolean {
  if (el instanceof HTMLTextAreaElement) return false;
  return (
    el.type === "number" ||
    el.inputMode === "decimal" ||
    el.inputMode === "numeric"
  );
}

export const LINHAS_LETRAS = [
  ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
  ["a", "s", "d", "f", "g", "h", "j", "k", "l", "ç"],
  ["z", "x", "c", "v", "b", "n", "m", "-", ".", "/"],
];

export const LINHAS_NUMEROS = [
  ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
  ["@", "#", "$", "%", "&", "*", "(", ")", "+", "="],
  ["_", ":", ";", "!", "?", ",", '"', "'", "<", ">"],
];
