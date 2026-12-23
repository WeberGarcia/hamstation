<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Gráfico de série temporal com o uPlot (leve, feito para muitos pontos e
  para rodar 24 h no Chromium do Raspberry Pi). Ocupa todo o espaço do pai,
  acompanha o tamanho e é recriado com as cores quando o tema muda.
-->
<script lang="ts" module>
  export interface Cores {
    texto: string;
    fraco: string;
    grade: string;
    destaque: string;
    ambar: string;
    ok: string;
    alerta: string;
    perigo: string;
    fonte: string;
  }
</script>

<script lang="ts">
  import uPlot from 'uplot';
  import 'uplot/dist/uPlot.min.css';

  import { untrack } from 'svelte';

  import { preferencias } from '../preferencias.svelte';

  let {
    opcoes,
    dados,
    rotulo,
    aoCursor,
  }: {
    /** Monta as opções do uPlot com as cores do tema (sem largura e altura). */
    opcoes: (cores: Cores) => Omit<uPlot.Options, 'width' | 'height'>;
    dados: uPlot.AlignedData;
    rotulo: string;
    /** Índice do ponto sob o dedo ou o mouse (null quando sai do gráfico). */
    aoCursor?: (indice: number | null) => void;
  } = $props();

  let caixa: HTMLDivElement;
  let grafico: uPlot | null = null;

  function lerCores(): Cores {
    const s = getComputedStyle(document.documentElement);
    const v = (nome: string) => s.getPropertyValue(nome).trim();
    return {
      texto: v('--texto-suave'),
      fraco: v('--texto-fraco'),
      grade: v('--borda'),
      destaque: v('--destaque'),
      ambar: v('--ambar'),
      ok: v('--ok'),
      alerta: v('--alerta'),
      perigo: v('--perigo'),
      fonte: v('--fonte-mono'),
    };
  }

  $effect(() => {
    void preferencias.temaAtivo; // recria com as cores do tema novo
    const base = opcoes(lerCores());
    const { width, height } = caixa.getBoundingClientRect();
    const g = new uPlot(
      {
        ...base,
        width: Math.max(80, Math.floor(width)),
        height: Math.max(60, Math.floor(height)),
        hooks: {
          ...base.hooks,
          setCursor: [
            ...(base.hooks?.setCursor ?? []),
            (u: uPlot) => aoCursor?.(u.cursor.idx ?? null),
          ],
        },
      },
      untrack(() => dados),
      caixa,
    );
    grafico = g;
    const observador = new ResizeObserver(([entrada]) => {
      const { width: l, height: a } = entrada.contentRect;
      if (l > 0 && a > 0) g.setSize({ width: Math.floor(l), height: Math.floor(a) });
    });
    observador.observe(caixa);
    return () => {
      observador.disconnect();
      g.destroy();
      grafico = null;
    };
  });

  $effect(() => {
    const d = dados;
    untrack(() => grafico?.setData(d));
  });
</script>

<div class="grafico" bind:this={caixa} role="img" aria-label={rotulo}></div>

<style>
  .grafico {
    position: relative;
    width: 100%;
    height: 100%;
    min-height: 0;
    overflow: hidden;
  }
  /* O uPlot posiciona tudo em absoluto; a legenda própria fica desligada. */
  .grafico :global(.uplot) {
    position: absolute;
    inset: 0;
    font-family: var(--fonte-mono);
  }
  .grafico :global(.u-cursor-x),
  .grafico :global(.u-cursor-y) {
    border-color: var(--texto-fraco) !important;
  }
</style>
