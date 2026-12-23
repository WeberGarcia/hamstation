<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Mapa dos satélites (Fase 5, entrega 5d): onde cada satélite está agora,
  a área da Terra que o enxerga (alcance) e o rastro dos próximos 100
  minutos do satélite escolhido, sobre a sombra da noite.
-->
<script lang="ts">
  import { geoCircle } from 'd3-geo';

  import { api } from '../api';
  import { locatorParaCoordenadas } from '../geo';
  import { caminho, continentes, grade, ponto, sombra } from '../mapaBase';
  import { relogio } from '../relogio.svelte';
  import { alcanceGraus } from '../satelites';
  import { pontoSubsolar } from '../sol';
  import type { Estacao, PontoRastro, PosicaoSatelite, SateliteInfo } from '../tipos';

  let {
    estacao,
    satelites,
    posicoes,
    escolhido,
    aoEscolher,
  }: {
    estacao: Estacao | null;
    satelites: SateliteInfo[];
    posicoes: Map<number, PosicaoSatelite>;
    escolhido: number | null;
    aoEscolher: (norad: number) => void;
  } = $props();

  const TOPO = 10;
  const ALTURA = 140;
  const local = $derived(locatorParaCoordenadas(estacao?.grid_locator));
  const minuto = $derived(Math.floor(relogio.agora.getTime() / 60_000));
  const noite = $derived(sombra(pontoSubsolar(new Date(minuto * 60_000))));
  const km = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });

  const itens = $derived(
    satelites
      .map((s) => ({ s, p: posicoes.get(s.norad) }))
      .filter((x): x is { s: SateliteInfo; p: PosicaoSatelite } => x.p != null),
  );
  const atual = $derived(itens.find((x) => x.s.norad === escolhido) ?? null);
  const alcance = $derived(
    atual
      ? caminho(
          geoCircle()
            .center([atual.p.longitude, atual.p.latitude])
            .radius(alcanceGraus(atual.p.altitude_km))(),
        )
      : null,
  );

  let rastro = $state<PontoRastro[]>([]);
  // O rastro é pedido de novo a cada 5 minutos (ou ao trocar de satélite).
  const bloco = $derived(Math.floor(minuto / 5));
  $effect(() => {
    const norad = escolhido;
    void bloco;
    if (norad == null) {
      rastro = [];
      return;
    }
    let cancelado = false;
    api
      .rastro(norad, 100)
      .then((r) => {
        if (!cancelado) rastro = r;
      })
      .catch(() => {
        if (!cancelado) rastro = [];
      });
    return () => {
      cancelado = true;
    };
  });
  const linhaRastro = $derived(
    rastro.length > 1
      ? caminho({
          type: 'LineString',
          coordinates: rastro.map((r) => [r.longitude, r.latitude]),
        })
      : null,
  );
</script>

<section class="cartao mapa" aria-label="Mapa dos satélites">
  <svg
    viewBox="0 {TOPO} 360 {ALTURA}"
    role="img"
    aria-label="Mapa-múndi com a posição dos satélites"
    data-testid="satelites-mapa"
  >
    <rect x="0" y="0" width="360" height="180" class="oceano" />
    <path d={grade} class="grade" />
    <path d={continentes} class="terra" />
    {#if noite}
      <image href={noite} x="0" y="0" width="360" height="180" preserveAspectRatio="none" />
    {/if}
    {#if alcance}
      <path d={alcance} class="alcance" data-testid="satelites-alcance" />
    {/if}
    {#if linhaRastro}
      <path d={linhaRastro} class="rastro" data-testid="satelites-rastro" />
    {/if}
    {#if local}
      {@const pl = ponto(local)}
      <circle cx={pl.x} cy={pl.y} r="4.5" class="estacao-halo" />
      <circle cx={pl.x} cy={pl.y} r="2" class="estacao" />
    {/if}
    {#each itens as { s, p } (s.norad)}
      {@const xy = ponto({ lat: p.latitude, lon: p.longitude })}
      <g
        class="sat"
        class:escolhido={s.norad === escolhido}
        class:visivel={p.elevacao > 0}
        role="button"
        tabindex="0"
        aria-label="{s.nome}{p.elevacao > 0 ? ', visível da estação' : ''}"
        onclick={() => aoEscolher(s.norad)}
        onkeydown={(e) => (e.key === 'Enter' || e.key === ' ') && aoEscolher(s.norad)}
        data-testid="satelite-mapa"
      >
        <circle cx={xy.x} cy={xy.y} r="7" class="alvo" />
        <circle cx={xy.x} cy={xy.y} r={s.norad === escolhido ? 2.8 : 2} class="ponto" />
        <text x={xy.x + 3.5} y={xy.y - 2.5} class="rotulo">{s.nome.replace(/ \(.*\)$/, '')}</text>
      </g>
    {/each}
  </svg>
  <div class="legenda">
    {#if atual}
      <span><strong>{atual.s.nome}</strong></span>
      <span>{km.format(atual.p.altitude_km)} km de altitude</span>
      <span>
        {atual.p.elevacao > 0
          ? `visível da estação a ${km.format(atual.p.elevacao)}°`
          : 'abaixo do horizonte da estação'}
      </span>
      <span><i class="leg alc"></i>alcance agora</span>
      <span><i class="leg ras"></i>próximos 100 min</span>
    {:else}
      <span>Toque num satélite para ver o alcance e o rastro.</span>
    {/if}
  </div>
</section>

<style>
  .cartao {
    flex: 1;
    display: flex;
    flex-direction: column;
    min-height: 0;
    padding: 10px 12px 8px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: linear-gradient(180deg, var(--fundo-cartao), var(--fundo-elevado));
  }
  svg {
    flex: 1;
    min-height: 0;
    width: 100%;
  }
  .oceano {
    fill: var(--fundo);
  }
  .grade {
    fill: none;
    stroke: var(--borda);
    stroke-width: 0.25;
  }
  .terra {
    fill: color-mix(in srgb, var(--texto-suave) 30%, var(--fundo-cartao));
    stroke: color-mix(in srgb, var(--texto-suave) 45%, transparent);
    stroke-width: 0.25;
  }
  .alcance {
    fill: color-mix(in srgb, var(--destaque) 14%, transparent);
    stroke: var(--destaque);
    stroke-width: 0.5;
  }
  .rastro {
    fill: none;
    stroke: var(--ambar);
    stroke-width: 0.7;
    stroke-dasharray: 2 1.2;
  }
  .estacao-halo {
    fill: none;
    stroke: var(--texto);
    stroke-width: 0.8;
    opacity: 0.6;
  }
  .estacao {
    fill: var(--texto);
    stroke: var(--fundo);
    stroke-width: 0.8;
  }
  .sat {
    cursor: pointer;
    outline: none;
  }
  .alvo {
    fill: transparent;
  }
  .ponto {
    fill: var(--texto-suave);
    stroke: var(--fundo);
    stroke-width: 0.5;
  }
  .visivel .ponto {
    fill: var(--ok);
  }
  .escolhido .ponto {
    fill: var(--destaque);
  }
  .rotulo {
    font-size: 4px;
    fill: var(--texto-suave);
    paint-order: stroke;
    stroke: var(--fundo);
    stroke-width: 0.8;
  }
  .escolhido .rotulo {
    fill: var(--destaque);
    font-weight: 700;
  }
  .legenda {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 16px;
    font-size: 12px;
    color: var(--texto-suave);
  }
  .leg {
    display: inline-block;
    width: 14px;
    height: 8px;
    margin-right: 5px;
    border-radius: 2px;
    vertical-align: middle;
  }
  .leg.alc {
    background: color-mix(in srgb, var(--destaque) 40%, transparent);
    border: 1px solid var(--destaque);
  }
  .leg.ras {
    border-top: 2px dashed var(--ambar);
    height: 0;
  }
</style>
