<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Diálogo de confirmação. Ações críticas nunca acontecem com um toque só
  (seção 18): o botão de confirmar fica longe do de cancelar e, com
  `segurarMs`, só confirma se for mantido pressionado por esse tempo.
-->
<script lang="ts">
  import type { Snippet } from 'svelte';

  import Botao from './Botao.svelte';

  let {
    titulo,
    textoConfirmar = 'Confirmar',
    variante = 'primario',
    segurarMs = 0,
    onconfirmar,
    oncancelar,
    children,
  }: {
    titulo: string;
    textoConfirmar?: string;
    variante?: 'primario' | 'perigo';
    segurarMs?: number;
    onconfirmar: () => void;
    oncancelar: () => void;
    children: Snippet;
  } = $props();

  let progresso = $state(0);
  let inicio = 0;
  let quadro = 0;

  function comecar() {
    if (!segurarMs) return;
    inicio = performance.now();
    const passo = (agora: number) => {
      progresso = Math.min(1, (agora - inicio) / segurarMs);
      if (progresso >= 1) {
        onconfirmar();
      } else {
        quadro = requestAnimationFrame(passo);
      }
    };
    quadro = requestAnimationFrame(passo);
  }

  function soltar() {
    cancelAnimationFrame(quadro);
    if (progresso < 1) progresso = 0;
  }

  function teclado(evento: KeyboardEvent) {
    if (evento.key === 'Escape') oncancelar();
  }
</script>

<svelte:window onkeydown={teclado} />

<div class="fundo" role="presentation">
  <div class="dialogo" role="alertdialog" aria-modal="true" aria-label={titulo}>
    <h2>{titulo}</h2>
    <div class="texto">{@render children()}</div>
    <div class="acoes">
      <Botao onclick={oncancelar}>Cancelar</Botao>
      {#if segurarMs}
        <Botao
          {variante}
          onpointerdown={comecar}
          onpointerup={soltar}
          onpointerleave={soltar}
          style="--progresso: {progresso}"
          aria-label="{textoConfirmar} (mantenha pressionado)"
        >
          <span class="carga" aria-hidden="true"></span>
          Segure para {textoConfirmar.toLowerCase()}
        </Botao>
      {:else}
        <Botao {variante} onclick={onconfirmar}>{textoConfirmar}</Botao>
      {/if}
    </div>
  </div>
</div>

<style>
  .fundo {
    position: fixed;
    inset: 0;
    z-index: 30;
    display: grid;
    place-items: center;
    background: rgb(0 0 0 / 55%);
  }
  .dialogo {
    width: min(480px, calc(100vw - 32px));
    padding: 24px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: var(--fundo-elevado);
    box-shadow: 0 20px 60px rgb(0 0 0 / 40%);
  }
  h2 {
    margin: 0 0 8px;
    font-size: 20px;
  }
  .texto {
    color: var(--texto-suave);
    margin-bottom: 24px;
  }
  .acoes {
    display: flex;
    justify-content: space-between;
    gap: 24px;
  }
  .acoes :global(button) {
    position: relative;
    overflow: hidden;
  }
  .carga {
    position: absolute;
    inset: 0;
    width: calc(var(--progresso, 0) * 100%);
    background: rgb(255 255 255 / 25%);
  }
</style>
