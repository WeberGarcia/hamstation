<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Atividade por banda (Fase 4, entrega 4c): quantos spots cada banda recebeu
  em cada fatia de tempo, guardados pela própria estação. Mostra de relance
  quais bandas estão abrindo ou fechando.
-->
<script lang="ts">
  import { onMount } from 'svelte';

  import { api } from '../api';
  import { corFaixa, FAIXAS_HF, intensidade } from '../dx';
  import type { AtividadeDx } from '../tipos';

  const PERIODOS = [
    { horas: 3, passo: 10, nome: '3 h' },
    { horas: 6, passo: 15, nome: '6 h' },
    { horas: 24, passo: 60, nome: '24 h' },
  ];
  let periodo = $state(1);
  let dados = $state<AtividadeDx | null>(null);
  let erro = $state<string | null>(null);

  async function carregar() {
    const p = PERIODOS[periodo];
    try {
      dados = await api.atividade(p.horas, p.passo);
      erro = null;
    } catch (e) {
      erro = (e as Error).message;
    }
  }

  onMount(() => {
    const id = setInterval(carregar, 60_000);
    return () => clearInterval(id);
  });
  $effect(() => {
    void periodo;
    carregar();
  });

  const faixas = $derived(FAIXAS_HF.filter((f) => dados?.faixas[f]));
  const maximo = $derived(Math.max(0, ...Object.values(dados?.faixas ?? {}).flat()));
  const colunas = $derived(dados ? (Object.values(dados.faixas)[0]?.length ?? 0) : 0);

  function rotulo(i: number): string {
    if (!dados) return '';
    const t = new Date(new Date(dados.inicio).getTime() + i * dados.passo_min * 60_000);
    return t.toISOString().slice(11, 16);
  }
  const total = (f: string) => dados?.faixas[f].reduce((a, b) => a + b, 0) ?? 0;
  // Rótulos de hora a cada ~6 colunas, para não amontoar.
  const cadaRotulo = $derived(Math.max(1, Math.round(colunas / 6)));
</script>

<section class="cartao atividade" aria-label="Atividade por banda">
  <header>
    <h2>Spots por banda</h2>
    <div class="periodos" role="radiogroup" aria-label="Período">
      {#each PERIODOS as p, i (p.nome)}
        <button role="radio" aria-checked={periodo === i} onclick={() => (periodo = i)}>{p.nome}</button>
      {/each}
    </div>
  </header>
  {#if erro}
    <p class="vazio">Não foi possível carregar: {erro}</p>
  {:else if dados && faixas.length}
    <div class="grade" style:--colunas={colunas} role="img" aria-label="Mapa de calor de spots por banda e horário">
      {#each faixas as f (f)}
        <span class="faixa" style:--cor={corFaixa(f)}>{f}</span>
        {#each dados.faixas[f] as n, i (i)}
          <span
            class="celula"
            style:--cor={corFaixa(f)}
            style:--forca={intensidade(n, maximo)}
            title="{f} · {rotulo(i)} UTC · {n} spot{n === 1 ? '' : 's'}"
            data-testid="celula-{f}-{i}"
          ></span>
        {/each}
        <span class="total mono" data-testid="total-{f}">{total(f)}</span>
      {/each}
      <span></span>
      {#each Array.from({ length: colunas }, (_, i) => i) as i (i)}
        <span class="hora mono">{i % cadaRotulo === 0 ? rotulo(i) : ''}</span>
      {/each}
      <span class="hora">UTC</span>
    </div>
  {:else}
    <p class="vazio">{dados ? 'Ainda não há spots guardados neste período.' : 'Carregando…'}</p>
  {/if}
  <footer>
    Cada célula soma os spots recebidos em {dados?.passo_min ?? PERIODOS[periodo].passo} min; quanto
    mais forte a cor, mais movimento. Fonte: spots guardados pela estação.
  </footer>
</section>

<style>
  .atividade {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    padding: 12px 14px 10px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: linear-gradient(180deg, var(--fundo-cartao), var(--fundo-elevado));
  }
  header {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  h2 {
    margin: 0 auto 0 0;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--texto-suave);
  }
  .periodos {
    display: flex;
    gap: 4px;
    padding: 3px;
    border-radius: 12px;
    border: 1px solid var(--borda);
    background: var(--fundo-elevado);
  }
  .periodos button {
    min-width: 64px;
    min-height: 40px;
    border: 0;
    border-radius: 9px;
    background: none;
    color: var(--texto-suave);
    font: inherit;
    font-weight: 600;
    cursor: pointer;
  }
  .periodos button[aria-checked='true'] {
    background: var(--fundo-cartao);
    color: var(--destaque);
    box-shadow: inset 0 0 0 1px var(--destaque);
  }
  .grade {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 56px repeat(var(--colunas), 1fr) 48px;
    grid-auto-rows: minmax(18px, 1fr);
    gap: 3px;
    margin-top: 10px;
    align-items: stretch;
  }
  .faixa {
    align-self: center;
    font-size: 12px;
    font-weight: 700;
    color: var(--cor);
  }
  .celula {
    border-radius: 3px;
    background: color-mix(in srgb, var(--cor) calc(var(--forca) * 100%), var(--fundo-elevado));
    outline: 1px solid color-mix(in srgb, var(--borda) 50%, transparent);
  }
  .total {
    align-self: center;
    text-align: right;
    font-size: 13px;
  }
  .hora {
    align-self: start;
    font-size: 10px;
    color: var(--texto-fraco);
    white-space: nowrap;
  }
  .vazio {
    margin: auto;
    color: var(--texto-fraco);
  }
  footer {
    padding-top: 6px;
    font-size: 11px;
    color: var(--texto-fraco);
  }
</style>
