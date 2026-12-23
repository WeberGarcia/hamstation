<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Teclado na tela (Fase 7a). No quiosque da tela de 7" não há teclado físico:
  ao tocar num campo de texto, este teclado aparece embaixo. Ele faz parte da
  própria interface (não depende do teclado do sistema) e as teclas não tiram
  o foco do campo. Senhas digitadas aqui não aparecem em lugar nenhum além do
  próprio campo.
-->
<script lang="ts">
  import { onMount } from 'svelte';

  import { quiosque } from '../quiosque.svelte';
  import {
    LINHAS_LETRAS,
    LINHAS_NUMEROS,
    apagar,
    inserir,
    numerico,
    usaTeclado,
    type Edicao,
  } from '../teclado';

  let campo = $state<HTMLInputElement | HTMLTextAreaElement | null>(null);
  let maiusculas = $state(false);
  let numeros = $state(false);

  const linhas = $derived(numeros ? LINHAS_NUMEROS : LINHAS_LETRAS);
  let altura = $state(0);

  // A interface encolhe pela altura do teclado (ver .tela no App).
  $effect(() => {
    const raiz = document.documentElement.style;
    if (campo && altura > 0) {
      raiz.setProperty('--altura-teclado', `${altura}px`);
      const el = campo;
      requestAnimationFrame(() => el.scrollIntoView({ block: 'nearest' }));
    } else {
      raiz.removeProperty('--altura-teclado');
    }
  });

  onMount(() => {
    const focou = (e: FocusEvent) => {
      if (!quiosque.teclado || !usaTeclado(e.target)) return;
      campo = e.target;
      numeros = numerico(campo);
      // Campos de indicativo vêm em maiúsculas.
      maiusculas = campo.getAttribute('autocapitalize') === 'characters';
    };
    const saiu = (e: FocusEvent) => {
      if (e.target === campo) campo = null;
    };
    document.addEventListener('focusin', focou);
    document.addEventListener('focusout', saiu);
    return () => {
      document.removeEventListener('focusin', focou);
      document.removeEventListener('focusout', saiu);
    };
  });

  function selecao(el: HTMLInputElement | HTMLTextAreaElement): [number, number] {
    try {
      const inicio = el.selectionStart;
      if (inicio !== null) return [inicio, el.selectionEnd ?? inicio];
    } catch {
      /* type=number não tem seleção */
    }
    return [el.value.length, el.value.length];
  }

  function aplicar(fn: (valor: string, inicio: number, fim: number) => Edicao) {
    const el = campo;
    if (!el) return;
    const [inicio, fim] = selecao(el);
    const { valor, cursor } = fn(el.value, inicio, fim);
    const limite = el.maxLength > 0 ? el.maxLength : Infinity;
    if (valor.length > limite) return;
    el.value = valor;
    try {
      el.setSelectionRange(cursor, cursor);
    } catch {
      /* type=number */
    }
    // Avisa o Svelte (bind:value) e quem mais escuta o campo.
    el.dispatchEvent(new Event('input', { bubbles: true }));
  }

  function tecla(texto: string) {
    const t = maiusculas ? texto.toUpperCase() : texto;
    aplicar((v, a, b) => inserir(v, a, b, t));
  }

  function confirmar() {
    const el = campo;
    if (!el) return;
    if (el.form) {
      el.form.requestSubmit();
    } else {
      el.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
    }
  }

  function fechar() {
    campo?.blur();
    campo = null;
  }

  /** As teclas não podem roubar o foco do campo. */
  function segurarFoco(e: PointerEvent) {
    e.preventDefault();
  }
</script>

{#if campo}
  <div
    class="teclado"
    role="group"
    aria-label="Teclado na tela"
    data-testid="teclado-tela"
    bind:clientHeight={altura}
    onpointerdown={segurarFoco}
  >
    {#each linhas as linha, i (i)}
      <div class="linha">
        {#each linha as t (t)}
          <button type="button" tabindex="-1" onclick={() => tecla(t)}>
            {maiusculas ? t.toUpperCase() : t}
          </button>
        {/each}
      </div>
    {/each}
    <div class="linha">
      <button
        type="button"
        tabindex="-1"
        class="larga"
        aria-pressed={maiusculas}
        aria-label="Maiúsculas"
        onclick={() => (maiusculas = !maiusculas)}>⇧</button
      >
      <button
        type="button"
        tabindex="-1"
        class="larga"
        aria-label={numeros ? 'Letras' : 'Números e símbolos'}
        onclick={() => (numeros = !numeros)}>{numeros ? 'abc' : '123'}</button
      >
      <button type="button" tabindex="-1" class="espaco" aria-label="Espaço" onclick={() => tecla(' ')}
        >espaço</button
      >
      <button
        type="button"
        tabindex="-1"
        class="larga"
        aria-label="Apagar"
        onclick={() => aplicar(apagar)}>⌫</button
      >
      <button type="button" tabindex="-1" class="larga ok" aria-label="Confirmar" onclick={confirmar}
        >OK</button
      >
      <button type="button" tabindex="-1" class="larga" aria-label="Fechar o teclado" onclick={fechar}
        >▾</button
      >
    </div>
  </div>
{/if}

<style>
  .teclado {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 60;
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 8px;
    background: var(--fundo-elevado);
    border-top: 1px solid var(--borda);
    box-shadow: 0 -10px 30px rgb(0 0 0 / 35%);
    touch-action: manipulation;
    user-select: none;
  }
  .linha {
    display: flex;
    gap: 6px;
  }
  button {
    flex: 1;
    min-height: 52px;
    border: 1px solid var(--borda);
    border-radius: 10px;
    background: var(--fundo-cartao);
    color: var(--texto);
    font: inherit;
    font-size: 20px;
    font-weight: 600;
    cursor: pointer;
  }
  button:active {
    background: color-mix(in srgb, var(--destaque) 25%, var(--fundo-cartao));
  }
  .larga {
    flex: 1.5;
    font-size: 18px;
  }
  .espaco {
    flex: 5;
    font-size: 15px;
    color: var(--texto-suave);
  }
  .ok {
    color: #04141a;
    background: var(--destaque);
    border-color: var(--destaque);
  }
  button[aria-pressed='true'] {
    color: var(--destaque);
    border-color: var(--destaque);
  }
</style>
