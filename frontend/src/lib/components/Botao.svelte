<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { HTMLButtonAttributes } from 'svelte/elements';

  type Variante = 'primario' | 'secundario' | 'perigo';
  let {
    variante = 'secundario',
    children,
    ...resto
  }: { variante?: Variante; children: Snippet } & HTMLButtonAttributes = $props();
</script>

<button class="botao {variante}" {...resto}>
  {@render children()}
</button>

<style>
  .botao {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    min-height: var(--toque);
    min-width: var(--toque);
    padding: 0 20px;
    border-radius: 12px;
    border: 1px solid var(--borda);
    background: var(--fundo-elevado);
    color: var(--texto);
    font: inherit;
    font-weight: 600;
    cursor: pointer;
  }
  .botao:active:not(:disabled) {
    transform: scale(0.98);
  }
  .botao:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
  .primario {
    background: var(--destaque);
    border-color: var(--destaque);
    color: var(--fundo);
  }
  .perigo {
    background: transparent;
    border-color: var(--perigo);
    color: var(--perigo);
  }
</style>
