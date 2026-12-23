<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Mapa local do APRS (Fase 5, entrega 5f): projeção azimutal equidistante
  centrada na estação, com anéis de distância até o raio do filtro, o
  contorno da terra (Natural Earth 1:50m) e cada estação na cor da sua
  categoria. Quem está em movimento ganha um traço no sentido do rumo.
-->
<script lang="ts">
  import { geoAzimuthalEquidistant, geoCircle, geoPath } from 'd3-geo';
  import type { FeatureCollection, MultiPolygon, Polygon } from 'geojson';
  import { feature } from 'topojson-client';
  import type { GeometryCollection, Topology } from 'topojson-specification';

  import { aneis, rotulosLivres, simbolo } from '../aprs';
  import type { EstacaoAprs } from '../tipos';

  let {
    local,
    raioKm,
    estacoes,
    escolhida,
    aoEscolher,
  }: {
    local: { lat: number; lon: number };
    raioKm: number;
    estacoes: EstacaoAprs[];
    escolhida: string | null;
    aoEscolher: (chave: string) => void;
  } = $props();

  const LADO = 400;
  const R = 186;
  const RAIO_TERRA_KM = 6371;

  // O contorno detalhado só é carregado quando o mapa do APRS é aberto.
  let terra = $state<FeatureCollection<Polygon | MultiPolygon> | null>(null);
  $effect(() => {
    let cancelado = false;
    import('world-atlas/land-50m.json').then((m) => {
      const topo = (m.default ?? m) as unknown as Topology<{ land: GeometryCollection }>;
      if (!cancelado) {
        terra = feature(topo, topo.objects.land) as FeatureCollection<Polygon | MultiPolygon>;
      }
    });
    return () => {
      cancelado = true;
    };
  });

  const graus = $derived((raioKm / RAIO_TERRA_KM) * (180 / Math.PI));
  const projecao = $derived(
    geoAzimuthalEquidistant()
      .rotate([-local.lon, -local.lat])
      .scale(R / ((raioKm * 1.08) / RAIO_TERRA_KM))
      .translate([LADO / 2, LADO / 2])
      .clipAngle(graus * 1.08),
  );
  const caminho = $derived(geoPath(projecao));
  const contorno = $derived(terra ? caminho(terra) : null);
  const listaAneis = $derived(
    aneis(raioKm).map((km) => ({
      km,
      d: caminho(
        geoCircle()
          .center([local.lon, local.lat])
          .radius((km / RAIO_TERRA_KM) * (180 / Math.PI))(),
      ),
      y: LADO / 2 - (R / 1.08) * (km / raioKm),
    })),
  );
  const fmt = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });

  const pontos = $derived(
    estacoes
      .map((e) => {
        const xy = projecao([e.lon, e.lat]);
        return xy ? { e, x: xy[0], y: xy[1], cat: simbolo(e.tabela, e.simbolo, e.comentario).categoria } : null;
      })
      .filter((p): p is NonNullable<typeof p> => p != null),
  );
  // A escolhida é desenhada por último, por cima das outras.
  const desenho = $derived(
    [...pontos].sort((a, b) => Number(a.e.chave === escolhida) - Number(b.e.chave === escolhida)),
  );
  // A escolhida primeiro: o rótulo dela sempre aparece.
  const rotulos = $derived.by(() => {
    const ordem = [...pontos].sort(
      (a, b) => Number(b.e.chave === escolhida) - Number(a.e.chave === escolhida),
    );
    const livres = rotulosLivres(ordem);
    return new Set(ordem.filter((_, i) => livres[i]).map((p) => p.e.chave));
  });
</script>

<svg
  viewBox="0 0 {LADO} {LADO}"
  role="img"
  aria-label="Mapa das estações APRS em volta da estação"
  data-testid="aprs-mapa"
>
  <circle cx={LADO / 2} cy={LADO / 2} r={R} class="fundo" />
  {#if contorno}<path d={contorno} class="terra" />{/if}
  {#each listaAneis as a (a.km)}
    <path d={a.d} class="anel" />
    <text x={LADO / 2 + 3} y={a.y - 2} class="km">{fmt.format(a.km)} km</text>
  {/each}
  <line x1={LADO / 2} y1={LADO / 2 - R} x2={LADO / 2} y2={LADO / 2 + R} class="eixo" />
  <line x1={LADO / 2 - R} y1={LADO / 2} x2={LADO / 2 + R} y2={LADO / 2} class="eixo" />
  <text x={LADO / 2} y={LADO / 2 - R - 3} class="cardeal">N</text>
  <circle cx={LADO / 2} cy={LADO / 2} r="5" class="estacao-halo" />
  <circle cx={LADO / 2} cy={LADO / 2} r="2.4" class="estacao" />
  {#each desenho as { e, x, y, cat } (e.chave)}
    <g
      class="ponto {cat}"
      class:escolhida={e.chave === escolhida}
      role="button"
      tabindex="0"
      aria-label="{e.chave}, {simbolo(e.tabela, e.simbolo, e.comentario).nome}"
      onclick={() => aoEscolher(e.chave)}
      onkeydown={(ev) => (ev.key === 'Enter' || ev.key === ' ') && aoEscolher(e.chave)}
      data-testid="aprs-ponto"
    >
      <circle cx={x} cy={y} r="11" class="alvo" />
      {#if e.velocidade_kmh && e.velocidade_kmh > 3 && e.rumo != null}
        {@const rad = (e.rumo * Math.PI) / 180}
        <line x1={x} y1={y} x2={x + Math.sin(rad) * 10} y2={y - Math.cos(rad) * 10} class="rumo" />
      {/if}
      <circle cx={x} cy={y} r={e.chave === escolhida ? 5 : 3.6} class="marca" />
      {#if rotulos.has(e.chave)}
        <text x={x + 6} y={y - 5} class="rotulo indicativo">{e.chave}</text>
      {/if}
    </g>
  {/each}
</svg>

<style>
  svg {
    width: 100%;
    height: 100%;
    min-height: 0;
  }
  .fundo {
    fill: var(--fundo);
    stroke: var(--borda);
  }
  .terra {
    fill: color-mix(in srgb, var(--texto-suave) 22%, var(--fundo-cartao));
    stroke: color-mix(in srgb, var(--texto-suave) 40%, transparent);
    stroke-width: 0.6;
  }
  .anel {
    fill: none;
    stroke: var(--borda);
    stroke-width: 1;
    stroke-dasharray: 3 3;
  }
  .eixo {
    stroke: var(--borda);
    stroke-width: 0.6;
  }
  .km,
  .cardeal {
    font-size: 9px;
    fill: var(--texto-fraco);
  }
  .cardeal {
    text-anchor: middle;
    font-weight: 700;
  }
  .estacao-halo {
    fill: none;
    stroke: var(--texto);
    opacity: 0.6;
  }
  .estacao {
    fill: var(--texto);
  }
  .ponto {
    cursor: pointer;
    --cor: #cbd5e1;
  }
  .ponto.veiculo {
    --cor: var(--destaque);
  }
  .ponto.fixa {
    --cor: #9fb3cc;
  }
  .ponto.digi {
    --cor: #a78bfa;
  }
  .ponto.clima {
    --cor: #60a5fa;
  }
  .ponto.repetidora {
    --cor: var(--ok);
  }
  .ponto.pessoa {
    --cor: #f472b6;
  }
  .ponto.aereo,
  .ponto.servico {
    --cor: var(--ambar);
  }
  .ponto.nautico {
    --cor: #38bdf8;
  }
  .alvo {
    fill: transparent;
  }
  .marca {
    fill: var(--cor);
    stroke: var(--fundo);
    stroke-width: 1;
  }
  .escolhida .marca {
    stroke: var(--texto);
    stroke-width: 1.5;
  }
  .rumo {
    stroke: var(--cor);
    stroke-width: 1.4;
  }
  .rotulo {
    font-size: 9px;
    fill: var(--texto-suave);
    pointer-events: none;
  }
  .escolhida .rotulo {
    fill: var(--texto);
    font-weight: 700;
  }
</style>
