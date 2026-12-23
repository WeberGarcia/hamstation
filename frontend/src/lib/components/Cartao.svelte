<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<script lang="ts">
  import type { Snippet } from 'svelte';

  import { idade } from '../formato';
  import { relogio } from '../relogio.svelte';
  import type { Natureza } from '../tipos';

  let {
    titulo,
    fonte,
    obtidoEm,
    natureza = 'medido',
    classe = '',
    children,
  }: {
    titulo: string;
    fonte?: string;
    obtidoEm?: string;
    natureza?: Natureza;
    classe?: string;
    children: Snippet;
  } = $props();

  const rotulosNatureza: Record<Natureza, string> = {
    medido: '',
    previsto: 'PREVISÃO',
    simulado: 'SIMULADO',
  };
</script>

<section class="cartao {classe}" aria-label={titulo}>
  <header>
    <h2>{titulo}</h2>
    {#if rotulosNatureza[natureza]}
      <span class="natureza {natureza}">{rotulosNatureza[natureza]}</span>
    {/if}
  </header>
  <div class="conteudo">
    {@render children()}
  </div>
  {#if fonte}
    <footer>
      Fonte: {fonte}
      {#if obtidoEm}· atualizado {idade(new Date(obtidoEm), relogio.agora)}{/if}
    </footer>
  {/if}
</section>

<style>
  .cartao {
    display: flex;
    flex-direction: column;
    min-height: 0;
    padding: 14px 16px 10px;
    border-radius: var(--raio);
    background: linear-gradient(180deg, var(--fundo-cartao), var(--fundo-elevado));
    border: 1px solid var(--borda);
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 10px;
  }
  h2 {
    margin: 0;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--texto-suave);
  }
  .conteudo {
    flex: 1;
    min-height: 0;
  }
  footer {
    margin-top: 8px;
    font-size: 11px;
    color: var(--texto-fraco);
  }
  .natureza {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.08em;
    padding: 2px 8px;
    border-radius: 6px;
    color: var(--fundo);
    background: var(--ambar);
  }
</style>
