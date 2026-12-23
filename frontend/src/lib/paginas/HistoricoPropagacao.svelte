<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Histórico da propagação (Fase 3, entrega 3b): Kp, raios X, vento solar e
  fluxo solar com manchas, a partir das medições guardadas pela estação.
  Os horários são sempre em UTC, como nos logs de radioamador.
-->
<script lang="ts" module>
  // O período escolhido continua valendo ao sair e voltar para a página.
  let periodoEscolhido = $state('24h');
</script>

<script lang="ts">
  import uPlot from 'uplot';

  import { api } from '../api';
  import Grafico, { type Cores } from '../components/Grafico.svelte';
  import {
    alinhar,
    classeRaiosX,
    HORAS_MINIMAS_DIARIAS,
    horarioUtc,
    kpPorTom,
    NOMES_DATAS,
    PERIODOS,
    ultimo,
    type Alinhados,
    type Pontos,
  } from '../historico';
  import { navegacao } from '../navegacao.svelte';
  import type { ConsultaHistorico } from '../tipos';

  const ATUALIZAR_MS = 5 * 60 * 1000;

  let rapidas = $state<ConsultaHistorico | null>(null);
  let diarias = $state<ConsultaHistorico | null>(null);
  let erro = $state<string | null>(null);
  let carregando = $state(false);
  let atualizadoEm = $state<Date | null>(null);

  const periodo = $derived(PERIODOS.find((p) => p.id === periodoEscolhido) ?? PERIODOS[0]);
  const horasDiarias = $derived(Math.max(periodo.horas, HORAS_MINIMAS_DIARIAS));
  const simulado = $derived(rapidas?.natureza === 'simulado');

  async function carregar() {
    carregando = true;
    try {
      const [r, d] = await Promise.all([
        api.historico(['kp', 'raiosx', 'velocidade', 'bz', 'bt'], periodo.horas),
        api.historico(['sfi', 'manchas'], horasDiarias),
      ]);
      rapidas = r;
      diarias = d;
      erro = null;
      atualizadoEm = new Date();
    } catch (e) {
      erro = e instanceof Error ? e.message : String(e);
    } finally {
      carregando = false;
    }
  }

  $effect(() => {
    void periodo.horas;
    void carregar();
    const id = setInterval(carregar, ATUALIZAR_MS);
    return () => clearInterval(id);
  });

  // O eixo de tempo mostra o período pedido inteiro, mesmo quando a estação
  // ainda não tem medições do começo dele (fica claro o que falta).
  const janela = (c: ConsultaHistorico | null): [number, number] | null =>
    c ? [Date.parse(c.desde) / 1000, Date.parse(c.ate) / 1000] : null;
  let janelaRapidas: [number, number] | null = null;
  let janelaDiarias: [number, number] | null = null;
  $effect(() => {
    janelaRapidas = janela(rapidas);
    janelaDiarias = janela(diarias);
  });
  const faixaX =
    (qual: () => [number, number] | null, folga = 0): uPlot.Range.Function =>
    (_u, min, max) => {
      const j = qual();
      return j ? [j[0] - folga, j[1] + folga] : [min - folga, max + folga];
    };

  const pts = (c: ConsultaHistorico | null, id: string): Pontos => c?.series[id]?.pontos ?? [];

  const dadosKp = $derived(kpPorTom(pts(rapidas, 'kp')));
  const dadosRaiosX = $derived(alinhar(pts(rapidas, 'raiosx')));
  const dadosVento = $derived(
    alinhar(pts(rapidas, 'velocidade'), pts(rapidas, 'bz'), pts(rapidas, 'bt')),
  );
  const dadosSol = $derived(alinhar(pts(diarias, 'sfi'), pts(diarias, 'manchas')));

  // Leitura do cursor (toque ou mouse) em cada gráfico; null mostra o último ponto.
  let cursor = $state<Record<string, number | null>>({});
  const numero = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 });
  const inteiro = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });
  const umaCasa = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });
  const fmt = (v: number | null | undefined, sufixo = '') =>
    v == null ? '—' : `${numero.format(v)}${sufixo}`;
  const fmt0 = (v: number | null | undefined, sufixo = '') =>
    v == null ? '—' : `${inteiro.format(v)}${sufixo}`;
  const fmt1 = (v: number | null | undefined, sufixo = '') =>
    v == null ? '—' : `${umaCasa.format(v)}${sufixo}`;

  /** Valores na posição do cursor ou, sem cursor, o último ponto de cada série. */
  function leitura(id: string, dados: Alinhados): { t: number | null; v: (number | null)[] } {
    const [tempos, ...valores] = dados;
    const i = cursor[id] ?? null;
    if (i != null && i < tempos.length) return { t: tempos[i], v: valores.map((s) => s[i]) };
    return {
      t: tempos.length ? tempos[tempos.length - 1] : null,
      v: valores.map((s) => {
        for (let k = s.length - 1; k >= 0; k--) if (s[k] != null) return s[k];
        return null;
      }),
    };
  }

  // As três séries do Kp (por tom) têm um valor só por horário: leia direto dos pontos.
  const kpLido = $derived.by(() => {
    const p = pts(rapidas, 'kp');
    const i = cursor.kp;
    return i != null && i < p.length ? p[i] : ultimo(p);
  });
  const lerRaios = $derived(leitura('raiosx', dadosRaiosX));
  const lerVento = $derived(leitura('vento', dadosVento));
  const lerSol = $derived(leitura('sol', dadosSol));

  // Opções comuns dos gráficos -------------------------------------------------

  // Eixo de tempo em UTC, com os nomes de meses e dias em português.
  const fusoUtc = (s: number) => uPlot.tzDate(new Date(s * 1000), 'Etc/UTC');
  const datasPt = (tpl: string) => uPlot.fmtDate(tpl, NOMES_DATAS);

  function eixoTempo(c: Cores): uPlot.Axis {
    return {
      stroke: c.texto,
      font: `11px ${c.fonte}`,
      grid: { stroke: c.grade, width: 1 },
      ticks: { show: false },
      size: 22,
      values: rotulosTempo,
    };
  }

  /** Eixo de tempo em uma linha, no formato brasileiro: "18:00" ou "17/12" na virada do dia. */
  function rotulosTempo(_u: uPlot, splits: number[], _eixo: number, _esp: number, passo: number) {
    return splits.map((s) => {
      const iso = new Date(s * 1000).toISOString();
      const data = `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;
      if (passo >= 86400 || iso.slice(11, 16) === '00:00') return data;
      return iso.slice(11, 16);
    });
  }

  function eixoY(c: Cores, extra: Partial<uPlot.Axis> = {}): uPlot.Axis {
    return {
      stroke: c.texto,
      font: `11px ${c.fonte}`,
      grid: { stroke: c.grade, width: 1 },
      ticks: { show: false },
      size: 44,
      ...extra,
    };
  }

  /** Linhas tracejadas de referência (Kp 5, classes C e M, Bz zero). */
  function linhas(escala: string, refs: { valor: number; cor: string; rotulo: string }[]) {
    return (u: uPlot) => {
      const ctx = u.ctx;
      ctx.save();
      ctx.setLineDash([5, 5]);
      ctx.lineWidth = devicePixelRatio;
      ctx.font = `${10 * devicePixelRatio}px sans-serif`;
      for (const r of refs) {
        const y = Math.round(u.valToPos(r.valor, escala, true));
        if (y < u.bbox.top || y > u.bbox.top + u.bbox.height) continue;
        ctx.strokeStyle = r.cor;
        ctx.fillStyle = r.cor;
        ctx.beginPath();
        ctx.moveTo(u.bbox.left, y);
        ctx.lineTo(u.bbox.left + u.bbox.width, y);
        ctx.stroke();
        const largura = ctx.measureText(r.rotulo).width;
        ctx.fillText(
          r.rotulo,
          u.bbox.left + u.bbox.width - largura - 4 * devicePixelRatio,
          y - 3 * devicePixelRatio,
        );
      }
      ctx.restore();
    };
  }

  function base(c: Cores): Partial<uPlot.Options> {
    return {
      tzDate: fusoUtc,
      fmtDate: datasPt,
      legend: { show: false },
      cursor: { y: false, points: { size: 8 }, drag: { x: false, y: false } },
      padding: [8, 8, 0, 0],
      axes: [eixoTempo(c)],
    };
  }

  const barras = uPlot.paths.bars!({ size: [0.75, 28], gap: 1 });

  function opcoesKp(c: Cores): Omit<uPlot.Options, 'width' | 'height'> {
    const serie = (rotulo: string, cor: string): uPlot.Series => ({
      label: rotulo,
      stroke: cor,
      fill: cor,
      paths: barras,
      points: { show: false },
    });
    return {
      ...base(c),
      // Meia barra de folga nas pontas, para a primeira e a última não ficarem cortadas.
      scales: {
        x: { time: true, range: faixaX(() => janelaRapidas, 5400) },
        y: { range: [0, 9] },
      },
      axes: [eixoTempo(c), eixoY(c, { size: 28, splits: () => [0, 3, 5, 7, 9] })],
      series: [{}, serie('Calmo', c.ok), serie('Ativo', c.alerta), serie('Tempestade', c.perigo)],
      hooks: { draw: [linhas('y', [{ valor: 5, cor: c.perigo, rotulo: 'G1' }])] },
    };
  }

  const CLASSE_POR_DECADA: Record<number, string> = { [-8]: 'A', [-7]: 'B', [-6]: 'C', [-5]: 'M', [-4]: 'X' };

  function opcoesRaiosX(c: Cores): Omit<uPlot.Options, 'width' | 'height'> {
    return {
      ...base(c),
      scales: {
        x: { time: true, range: faixaX(() => janelaRapidas) },
        y: {
          distr: 3,
          range: (_u, min, max) => [Math.min(1e-8, min ?? 1e-8), Math.max(1e-4, max ?? 1e-4)],
        },
      },
      axes: [
        eixoTempo(c),
        eixoY(c, {
          size: 28,
          // Uma linha por classe (A, B, C, M, X), sem as subdivisões do log.
          splits: (u) => {
            const [min, max] = [u.scales.y.min ?? 1e-8, u.scales.y.max ?? 1e-4];
            const saida = [];
            for (let e = Math.ceil(Math.log10(min)); e <= Math.floor(Math.log10(max)); e++) saida.push(10 ** e);
            return saida;
          },
          values: (_u, splits) => splits.map((v) => CLASSE_POR_DECADA[Math.round(Math.log10(v))] ?? ''),
        }),
      ],
      series: [
        {},
        {
          label: 'Raios X',
          stroke: c.destaque,
          width: 1.5,
          fill: `${c.destaque}24`,
          points: { show: false },
          spanGaps: true,
        },
      ],
      hooks: {
        draw: [
          linhas('y', [
            { valor: 1e-5, cor: c.perigo, rotulo: 'M: apagão de HF' },
            { valor: 1e-6, cor: c.alerta, rotulo: 'C' },
          ]),
        ],
      },
    };
  }

  function opcoesVento(c: Cores): Omit<uPlot.Options, 'width' | 'height'> {
    return {
      ...base(c),
      scales: {
        x: { time: true, range: faixaX(() => janelaRapidas) },
        v: { range: (_u, min, max) => [Math.min(250, min ?? 250), Math.max(700, max ?? 700)] },
        bz: { range: (_u, min, max) => {
          const m = Math.max(10, Math.abs(min ?? 0), Math.abs(max ?? 0));
          return [-m, m];
        } },
      },
      axes: [
        eixoTempo(c),
        eixoY(c, { scale: 'v', size: 40, stroke: c.destaque }),
        eixoY(c, { scale: 'bz', side: 1, size: 32, stroke: c.ambar, grid: { show: false } }),
      ],
      series: [
        {},
        { label: 'Velocidade', scale: 'v', stroke: c.destaque, width: 1.5, spanGaps: true, points: { show: false } },
        { label: 'Bz', scale: 'bz', stroke: c.ambar, width: 1.5, spanGaps: true, points: { show: false } },
        { label: 'Bt', scale: 'bz', stroke: c.fraco, width: 1, dash: [3, 3], spanGaps: true, points: { show: false } },
      ],
      hooks: { draw: [linhas('bz', [{ valor: 0, cor: c.fraco, rotulo: '' }])] },
    };
  }

  function opcoesSol(c: Cores): Omit<uPlot.Options, 'width' | 'height'> {
    return {
      ...base(c),
      scales: { x: { time: true, range: faixaX(() => janelaDiarias) }, sfi: {}, ssn: {} },
      axes: [
        eixoTempo(c),
        eixoY(c, { scale: 'sfi', size: 40, stroke: c.destaque }),
        eixoY(c, { scale: 'ssn', side: 1, size: 36, stroke: c.ambar, grid: { show: false } }),
      ],
      series: [
        {},
        { label: 'SFI', scale: 'sfi', stroke: c.destaque, width: 2, spanGaps: true, points: { size: 5 } },
        { label: 'Manchas', scale: 'ssn', stroke: c.ambar, width: 1.5, spanGaps: true, points: { size: 4 } },
      ],
    };
  }
</script>

{#snippet cartao(
  id: string,
  titulo: string,
  valor: string,
  quando: number | null,
  legenda: { cor: string; texto: string }[],
  vazio: boolean,
  grafico: import('svelte').Snippet,
)}
  <section class="cartao" aria-label="Histórico: {titulo}">
    <header>
      <h2>{titulo}</h2>
      {#if simulado}<span class="marca simulado">SIMULADO</span>{/if}
      <span class="leitura mono" data-testid="leitura-{id}">{valor}</span>
      <span class="quando">{quando != null ? horarioUtc(quando) : ''}</span>
    </header>
    <div class="area">
      {#if vazio}
        <p class="vazio">
          Ainda sem medições neste período. O histórico é gravado enquanto a estação está ligada.
        </p>
      {:else}
        {@render grafico()}
      {/if}
    </div>
    <footer>
      {#each legenda as l (l.texto)}<span class="item"><i style:background={l.cor}></i>{l.texto}</span>{/each}
      <span class="fonte">NOAA SWPC · UTC</span>
    </footer>
  </section>
{/snippet}

<div class="historico">
  <div class="graficos">
    {#snippet gKp()}
      <Grafico
        rotulo="Gráfico do índice Kp"
        opcoes={opcoesKp}
        dados={dadosKp}
        aoCursor={(i) => (cursor.kp = i)}
      />
    {/snippet}
    {@render cartao(
      'kp',
      'Índice Kp',
      fmt(kpLido?.[1]),
      kpLido?.[0] ?? null,
      [
        { cor: 'var(--ok)', texto: 'calmo' },
        { cor: 'var(--alerta)', texto: 'ativo' },
        { cor: 'var(--perigo)', texto: 'tempestade' },
      ],
      pts(rapidas, 'kp').length === 0,
      gKp,
    )}

    {#snippet gRaios()}
      <Grafico
        rotulo="Gráfico dos raios X"
        opcoes={opcoesRaiosX}
        dados={dadosRaiosX}
        aoCursor={(i) => (cursor.raiosx = i)}
      />
    {/snippet}
    {@render cartao(
      'raiosx',
      'Raios X (GOES)',
      classeRaiosX(lerRaios.v[0]),
      lerRaios.t,
      [{ cor: 'var(--destaque)', texto: 'fluxo 0,1–0,8 nm' }],
      pts(rapidas, 'raiosx').length === 0,
      gRaios,
    )}

    {#snippet gVento()}
      <Grafico
        rotulo="Gráfico do vento solar"
        opcoes={opcoesVento}
        dados={dadosVento}
        aoCursor={(i) => (cursor.vento = i)}
      />
    {/snippet}
    {@render cartao(
      'vento',
      'Vento solar',
      `${fmt0(lerVento.v[0], ' km/s')} · Bz ${fmt1(lerVento.v[1], ' nT')}`,
      lerVento.t,
      [
        { cor: 'var(--destaque)', texto: 'velocidade (km/s)' },
        { cor: 'var(--ambar)', texto: 'Bz (nT)' },
        { cor: 'var(--texto-fraco)', texto: 'Bt' },
      ],
      pts(rapidas, 'velocidade').length + pts(rapidas, 'bz').length === 0,
      gVento,
    )}

    {#snippet gSol()}
      <Grafico
        rotulo="Gráfico do fluxo solar e das manchas"
        opcoes={opcoesSol}
        dados={dadosSol}
        aoCursor={(i) => (cursor.sol = i)}
      />
    {/snippet}
    {@render cartao(
      'sol',
      'SFI e manchas',
      `SFI ${fmt0(lerSol.v[0])} · SSN ${fmt0(lerSol.v[1])}`,
      lerSol.t,
      [
        { cor: 'var(--destaque)', texto: 'SFI' },
        { cor: 'var(--ambar)', texto: `manchas · ${Math.round(horasDiarias / 24)} dias` },
      ],
      pts(diarias, 'sfi').length + pts(diarias, 'manchas').length === 0,
      gSol,
    )}
  </div>

  <aside class="controles" aria-label="Período do histórico">
    <div class="periodos" role="radiogroup" aria-label="Período">
      {#each PERIODOS as p (p.id)}
        <button
          role="radio"
          aria-checked={p.id === periodoEscolhido}
          class:ativo={p.id === periodoEscolhido}
          onclick={() => (periodoEscolhido = p.id)}
        >
          {p.rotulo}
        </button>
      {/each}
    </div>
    <p class="nota">
      Toque num gráfico para ler o valor naquele horário.
    </p>
    {#if erro}
      <p class="erro" role="alert">Não foi possível carregar o histórico: {erro}</p>
      <button class="link" onclick={() => navegacao.ir('fontes')}>Ver fontes de dados</button>
    {/if}
    <p class="nota fraca">
      {#if carregando}atualizando…{:else if atualizadoEm}atualizado às {atualizadoEm
          .toISOString()
          .slice(11, 16)} UTC{/if}
    </p>
  </aside>
</div>

<style>
  .historico {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 1fr 132px;
    gap: var(--espaco);
  }
  .graficos {
    display: grid;
    grid-template-columns: 1fr 1fr;
    grid-template-rows: 1fr 1fr;
    gap: var(--espaco);
    min-height: 0;
  }
  .cartao {
    display: flex;
    flex-direction: column;
    min-height: 0;
    min-width: 0;
    padding: 8px 10px 6px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: linear-gradient(180deg, var(--fundo-cartao), var(--fundo-elevado));
  }
  header {
    display: flex;
    align-items: baseline;
    gap: 8px;
    white-space: nowrap;
  }
  h2 {
    margin: 0;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--texto-suave);
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .leitura {
    margin-left: auto;
    font-size: 15px;
    font-weight: 700;
  }
  .quando {
    font-size: 11px;
    color: var(--texto-fraco);
  }
  .area {
    flex: 1;
    min-height: 0;
    margin-top: 4px;
  }
  .vazio {
    margin: 0;
    height: 100%;
    display: grid;
    place-items: center;
    text-align: center;
    font-size: 13px;
    color: var(--texto-fraco);
  }
  footer {
    display: flex;
    gap: 10px;
    padding-top: 4px;
    font-size: 11px;
    color: var(--texto-fraco);
    white-space: nowrap;
    overflow: hidden;
  }
  .item i {
    display: inline-block;
    width: 10px;
    height: 3px;
    margin-right: 4px;
    vertical-align: middle;
    border-radius: 2px;
  }
  .fonte {
    margin-left: auto;
  }
  .controles {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .periodos {
    display: grid;
    gap: 8px;
  }
  .periodos button {
    min-height: var(--toque);
    border-radius: 12px;
    border: 1px solid var(--borda);
    background: var(--fundo-cartao);
    color: var(--texto);
    font: inherit;
    font-weight: 600;
    cursor: pointer;
  }
  .periodos button.ativo {
    border-color: var(--destaque);
    background: color-mix(in srgb, var(--destaque) 18%, var(--fundo-cartao));
    color: var(--destaque);
  }
  .nota {
    margin: 0;
    font-size: 12px;
    color: var(--texto-suave);
  }
  .fraca {
    margin-top: auto;
    color: var(--texto-fraco);
  }
  .erro {
    margin: 0;
    font-size: 12px;
    color: var(--perigo);
  }
  .marca {
    padding: 1px 6px;
    border-radius: 6px;
    border: 1px solid var(--borda);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
  }
  .marca.simulado {
    border-color: var(--ambar);
    color: var(--ambar);
  }
  .link {
    min-height: 32px;
    border: 0;
    background: none;
    color: var(--destaque);
    font: inherit;
    text-decoration: underline;
    cursor: pointer;
    text-align: left;
  }
</style>
