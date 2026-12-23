<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Propagação (Fase 3): índices solares e geomagnéticos reais do NOAA SWPC.
  "Agora" (3a) mostra cada número com a fonte e o horário da medição; o que
  é previsão aparece marcado como PREVISÃO. "Bandas" (3c) mostra a condição
  de HF e VHF (N0NBH) e a absorção do DRAP. "Histórico" (3b) mostra os
  gráficos com as medições guardadas pela estação. "Mapa" (3d) mostra dia,
  noite, linha cinza e as balizas NCDXF no ar.
-->
<script lang="ts" module>
  // A aba escolhida continua valendo ao sair e voltar para a página.
  let aba = $state<'agora' | 'bandas' | 'mapa' | 'historico'>('agora');
</script>

<script lang="ts">
  import { navegacao } from '../navegacao.svelte';
  import { relogio } from '../relogio.svelte';
  import {
    desatualizado,
    lerIndiceA,
    lerKp,
    lerRaiosX,
    lerSfi,
    lerVento,
    tomEscala,
    type Tom,
  } from '../solar';
  import { tempoReal } from '../tempoReal.svelte';
  import type { Estacao, IndicadoresSolares } from '../tipos';
  import BandasPropagacao from './BandasPropagacao.svelte';
  import HistoricoPropagacao from './HistoricoPropagacao.svelte';
  import MapaPropagacao from './MapaPropagacao.svelte';

  let { estacao }: { estacao: Estacao | null } = $props();

  const msg = $derived(
    tempoReal.ultimo<{ indicadores: IndicadoresSolares }>('propagacao.solar'),
  );
  const ind = $derived(msg?.dados.indicadores ?? {});
  const simulado = $derived(msg?.natureza === 'simulado');

  const numero = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 });
  const fmt = (v: number | null | undefined, sufixo = '') =>
    v == null ? '—' : `${numero.format(v)}${sufixo}`;

  function quando(iso: string | null | undefined): string {
    if (!iso) return 'horário desconhecido';
    const d = new Date(iso);
    const hhmm = d.toISOString().slice(11, 16);
    const hoje = relogio.agora.toISOString().slice(0, 10) === d.toISOString().slice(0, 10);
    return hoje ? `${hhmm} UTC` : `${d.toISOString().slice(8, 10)}/${d.toISOString().slice(5, 7)} ${hhmm} UTC`;
  }

  // Intervalos de atualização de cada fonte (iguais aos do backend), para marcar dado velho.
  const intervalo: Record<string, number> = {
    kp: 900,
    sfi: 3600,
    escalas: 900,
    raiosx: 300,
    vento: 300,
    manchas: 21600,
    drap: 600,
    bandas: 3600,
  };
  const velho = (id: keyof IndicadoresSolares) =>
    desatualizado(ind[id]?.obtido_em, intervalo[id], relogio.agora);

  const escalas = [
    { id: 'R', nome: 'Apagões de rádio', dica: 'raios X das erupções' },
    { id: 'S', nome: 'Radiação solar', dica: 'prótons de alta energia' },
    { id: 'G', nome: 'Tempestade geomagnética', dica: 'ligada ao Kp' },
  ] as const;
</script>

{#snippet indicador(
  id: keyof IndicadoresSolares,
  titulo: string,
  valor: string,
  leitura: { tom: Tom; texto: string },
  detalhe: string,
  unidade = '',
)}
  <section class="indicador {leitura.tom}" aria-label={titulo}>
    <h2>{titulo}</h2>
    <div class="valor mono">
      <span data-testid="valor-{titulo}">{valor}</span>{#if unidade && valor !== '—'}<small
          class="unidade">{unidade}</small
        >{/if}
    </div>
    <p class="leitura">{leitura.texto}</p>
    {#if detalhe}<p class="detalhe">{detalhe}</p>{/if}
    <footer>
      {#if ind[id]}
        {ind[id]?.fonte} · medido {quando(ind[id]?.medido_em)}
        {#if velho(id)}<span class="velho">desatualizado</span>{/if}
      {:else}
        aguardando o NOAA SWPC
      {/if}
    </footer>
  </section>
{/snippet}

<main class="propagacao">
  <div class="abas" role="tablist" aria-label="Visão da propagação">
    <button role="tab" aria-selected={aba === 'agora'} onclick={() => (aba = 'agora')}>Agora</button>
    <button role="tab" aria-selected={aba === 'bandas'} onclick={() => (aba = 'bandas')}>Bandas</button>
    <button role="tab" aria-selected={aba === 'mapa'} onclick={() => (aba = 'mapa')}>Mapa</button>
    <button role="tab" aria-selected={aba === 'historico'} onclick={() => (aba = 'historico')}>
      Histórico
    </button>
  </div>
  {#if aba === 'historico'}
    <HistoricoPropagacao />
  {:else if Object.keys(ind).length === 0}
    <div class="vazio">
      <h1>Propagação</h1>
      <p>Aguardando os primeiros dados do NOAA SWPC.</p>
      <p class="fraco">
        Se demorar, veja o estado da conexão em
        <button class="link" onclick={() => navegacao.ir('fontes')}>Fontes de dados</button>.
      </p>
    </div>
  {:else if aba === 'mapa'}
    <MapaPropagacao {estacao} />
  {:else if aba === 'bandas'}
    <BandasPropagacao {ind} {simulado} {quando} />
  {:else}
    <div class="agora">
      <div class="indicadores">
        {@render indicador(
          'sfi',
          'Fluxo solar (SFI)',
          fmt(ind.sfi?.sfi),
          lerSfi(ind.sfi?.sfi),
          '',
        )}
        {@render indicador(
          'kp',
          'Índice Kp',
          fmt(ind.kp?.kp),
          lerKp(ind.kp?.kp),
          ind.kp ? `máximo nas últimas 24 h: ${fmt(ind.kp.kp_max_24h)}` : '',
        )}
        {@render indicador(
          'kp',
          'Índice A',
          fmt(ind.kp?.a),
          lerIndiceA(ind.kp?.a),
          'período de 3 h, junto com o Kp',
        )}
        {@render indicador(
          'manchas',
          'Manchas solares',
          fmt(ind.manchas?.ssn),
          { tom: 'neutro', texto: 'número de manchas do dia (SSN)' },
          '',
        )}
        {@render indicador(
          'raiosx',
          'Raios X',
          ind.raiosx?.classe ?? '—',
          lerRaiosX(ind.raiosx?.classe),
          ind.raiosx?.ultima_erupcao.classe
            ? `última erupção: ${ind.raiosx.ultima_erupcao.classe} às ${quando(ind.raiosx.ultima_erupcao.pico_em)}`
            : '',
        )}
        {@render indicador(
          'vento',
          'Vento solar',
          fmt(ind.vento?.velocidade),
          lerVento(ind.vento?.bz, ind.vento?.velocidade),
          ind.vento ? `Bz ${fmt(ind.vento.bz, ' nT')} · Bt ${fmt(ind.vento.bt, ' nT')}` : '',
          'km/s',
        )}
      </div>

      <section class="escalas" aria-label="Escalas NOAA">
        <header>
          <h2>Escalas NOAA</h2>
          {#if simulado}<span class="marca simulado">SIMULADO</span>{/if}
        </header>
        {#each escalas as e (e.id)}
          {@const nivel = ind.escalas?.atual[e.id] ?? null}
          <div class="escala">
            <span class="nivel {tomEscala(nivel)}" data-testid="escala-{e.id}">
              {e.id}{nivel ?? '–'}
            </span>
            <span class="nome">
              <strong>{e.nome}</strong>
              <small>
                {e.dica} · máx. 24 h: {e.id}{ind.escalas?.max_24h[e.id] ?? '–'}
              </small>
            </span>
          </div>
        {/each}
        {#if ind.escalas}
          {@const p = ind.escalas.previsao_amanha}
          <div class="previsao">
            <span class="marca">PREVISÃO</span>
            Amanhã: apagão de rádio menor {fmt(p.r_menor_pct, '%')}, maior {fmt(p.r_maior_pct, '%')} ·
            radiação {fmt(p.s_pct, '%')} · G{p.g ?? '–'}
          </div>
          <footer>
            {ind.escalas.fonte} · emitido {quando(ind.escalas.medido_em)}
            {#if velho('escalas')}<span class="velho">desatualizado</span>{/if}
          </footer>
        {/if}
      </section>
    </div>
  {/if}
</main>

<style>
  .propagacao {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 8px var(--espaco) var(--espaco);
  }
  .abas {
    display: flex;
    gap: 6px;
    align-self: flex-start;
    padding: 3px;
    border-radius: 12px;
    border: 1px solid var(--borda);
    background: var(--fundo-elevado);
  }
  .abas button {
    min-width: 112px;
    min-height: 40px;
    border: 0;
    border-radius: 9px;
    background: none;
    color: var(--texto-suave);
    font: inherit;
    font-weight: 600;
    cursor: pointer;
  }
  .abas button[aria-selected='true'] {
    background: var(--fundo-cartao);
    color: var(--destaque);
    box-shadow: inset 0 0 0 1px var(--destaque);
  }
  .agora {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 2fr 1fr;
    gap: var(--espaco);
  }
  .indicadores {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    grid-template-rows: repeat(2, 1fr);
    gap: var(--espaco);
    min-height: 0;
  }
  .indicador,
  .escalas {
    display: flex;
    flex-direction: column;
    min-height: 0;
    padding: 12px 14px 10px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: linear-gradient(180deg, var(--fundo-cartao), var(--fundo-elevado));
  }
  .indicador {
    border-top: 3px solid var(--borda);
  }
  .indicador.ok {
    border-top-color: var(--ok);
  }
  .indicador.alerta {
    border-top-color: var(--alerta);
  }
  .indicador.perigo {
    border-top-color: var(--perigo);
  }
  h2 {
    margin: 0;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--texto-suave);
  }
  .valor {
    margin-top: 6px;
    font-size: 40px;
    font-weight: 700;
    line-height: 1.1;
  }
  .ok .valor {
    color: var(--ok);
  }
  .alerta .valor {
    color: var(--alerta);
  }
  .perigo .valor {
    color: var(--perigo);
  }
  .unidade {
    margin-left: 6px;
    font-size: 16px;
    font-weight: 600;
    color: var(--texto-suave);
  }
  .leitura {
    margin: 4px 0 0;
    font-size: 14px;
  }
  .detalhe {
    margin: 4px 0 0;
    font-size: 12px;
    color: var(--texto-suave);
  }
  footer {
    margin-top: auto;
    padding-top: 6px;
    font-size: 11px;
    color: var(--texto-fraco);
  }
  .velho {
    margin-left: 4px;
    padding: 1px 6px;
    border-radius: 6px;
    border: 1px solid var(--alerta);
    color: var(--alerta);
  }
  .escalas header {
    display: flex;
    justify-content: space-between;
    margin-bottom: 6px;
  }
  .escala {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 8px 0;
    border-bottom: 1px solid var(--borda);
  }
  .nivel {
    display: grid;
    place-items: center;
    width: 56px;
    height: 48px;
    border-radius: 12px;
    font-family: var(--fonte-mono);
    font-size: 22px;
    font-weight: 800;
    background: var(--fundo-elevado);
    border: 2px solid var(--borda);
  }
  .nivel.ok {
    border-color: var(--ok);
    color: var(--ok);
  }
  .nivel.alerta {
    border-color: var(--alerta);
    color: var(--alerta);
  }
  .nivel.perigo {
    background: var(--perigo);
    border-color: var(--perigo);
    color: #fff;
  }
  .nome {
    display: grid;
  }
  .nome small {
    font-size: 12px;
    color: var(--texto-fraco);
  }
  .previsao {
    margin-top: 10px;
    font-size: 13px;
    color: var(--texto-suave);
  }
  .marca {
    margin-right: 4px;
    padding: 1px 6px;
    border-radius: 6px;
    border: 1px solid var(--borda);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
    color: var(--texto-fraco);
  }
  .marca.simulado {
    border-color: var(--ambar);
    color: var(--ambar);
  }
  .vazio {
    margin: auto;
    text-align: center;
  }
  .vazio h1 {
    margin: 0 0 8px;
  }
  .fraco {
    color: var(--texto-fraco);
  }
  .link {
    min-height: 32px;
    border: 0;
    background: none;
    color: var(--destaque);
    font: inherit;
    text-decoration: underline;
    cursor: pointer;
  }
</style>
