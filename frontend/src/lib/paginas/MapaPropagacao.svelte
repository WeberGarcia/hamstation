<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Mapa (Fase 3, entrega 3d): dia, noite e linha cinza no mapa-múndi, as
  janelas de linha cinza no local da estação e as balizas NCDXF/IARU que
  estão no ar agora, com distância e rumo. Tudo é calculado na estação a
  partir do relógio (acertado pelo servidor) e do grid locator; não depende
  da internet.
-->
<script lang="ts" module>
  import { caminho, continentes, grade, ponto, sombra } from '../mapaBase';

  // Recorte do mapa: de 80° N a 60° S (a Antártida quase não tem estações).
  const TOPO = 10;
  const ALTURA = 140;
  let banda = $state(0);
  // Spots de DX no mapa: liga e desliga, e vale ao sair e voltar.
  let mostrarSpots = $state(true);
</script>

<script lang="ts">
  import { BALIZAS, balizasNoAr } from '../balizas';
  import { corFaixa, pontosNoMapa } from '../dx';
  import { dx } from '../dx.svelte';
  import { caminhoLongo, distanciaKm, locatorParaCoordenadas, pontoCardeal, rumo } from '../geo';
  import { relogio } from '../relogio.svelte';
  import {
    alturaSol,
    janelasCinza,
    passagens,
    periodo,
    pontoSubsolar,
  } from '../sol';
  import type { Estacao } from '../tipos';

  let { estacao }: { estacao: Estacao | null } = $props();

  const CORES = ['#2fd4c4', '#3ddc84', '#ffb347', '#a78bfa', '#f472b6'];

  const local = $derived(locatorParaCoordenadas(estacao?.grid_locator));
  const fuso = $derived(estacao?.fuso_horario ?? 'America/Sao_Paulo');
  const hora = $derived(
    new Intl.DateTimeFormat('pt-BR', { timeZone: fuso, hour: '2-digit', minute: '2-digit' }),
  );
  const km = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });
  const graus = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });

  // O sombreamento muda devagar: recalcula uma vez por minuto.
  const minuto = $derived(Math.floor(relogio.agora.getTime() / 60_000));
  const instante = $derived(new Date(minuto * 60_000));
  const sol = $derived(pontoSubsolar(instante));
  const noite = $derived(sombra(sol));

  const noAr = $derived(balizasNoAr(relogio.agora));
  const ativas = $derived(new Set(noAr.map((n) => n.baliza.indicativo)));
  const selecionada = $derived(noAr[banda]);

  const alturaAqui = $derived(local ? alturaSol(local.lat, local.lon, sol) : null);
  const periodoAqui = $derived(alturaAqui == null ? null : periodo(alturaAqui));
  const janelas = $derived(local ? janelasCinza(local.lat, local.lon, instante) : []);
  const proximas = $derived(local ? passagens(local.lat, local.lon, instante).slice(0, 2) : []);

  const rota = $derived(
    local
      ? caminho({
          type: 'LineString',
          coordinates: [
            [local.lon, local.lat],
            [selecionada.baliza.coordenadas.lon, selecionada.baliza.coordenadas.lat],
          ],
        })
      : null,
  );

  const NOME_PERIODO = { dia: 'Dia', 'linha-cinza': 'Linha cinza', noite: 'Noite' };

  function distancia(coord: { lat: number; lon: number }): string {
    if (!local) return '—';
    const r = rumo(local, coord);
    return `${km.format(distanciaKm(local, coord))} km · ${graus.format(r)}° ${pontoCardeal(r)}`;
  }

  const pontoSol = $derived(ponto(sol));

  // Os mesmos filtros da página DX valem aqui; posição = centro do país (cty.dat).
  const MINUTOS_SPOTS = 30;
  const spots = $derived(pontosNoMapa(dx.filtrados, dx.procurados, relogio.agora, MINUTOS_SPOTS));
  const rotasProcurados = $derived(
    local && mostrarSpots
      ? spots
          .filter((s) => s.procurado)
          .map((s) => ({
            s,
            d: caminho({
              type: 'LineString',
              coordinates: [
                [local.lon, local.lat],
                [s.lon, s.lat],
              ],
            }),
          }))
      : [],
  );
</script>

<div class="mapa-pagina">
  <section class="cartao mapa" aria-label="Mapa de dia e noite">
    <header>
      <h2>Dia, noite e linha cinza</h2>
      <button
        class="alternar"
        aria-pressed={mostrarSpots}
        onclick={() => (mostrarSpots = !mostrarSpots)}
        data-testid="mostrar-spots"
      >
        Spots DX <span class="mono">{spots.length}</span>
      </button>
      <span class="marca">CALCULADO NA ESTAÇÃO</span>
    </header>
    <svg
      viewBox="0 {TOPO} 360 {ALTURA}"
      role="img"
      aria-label="Mapa-múndi com a sombra da noite, a linha cinza e as balizas no ar"
      data-testid="mapa-mundi"
    >
      <rect x="0" y="0" width="360" height="180" class="oceano" />
      <path d={grade} class="grade" />
      <path d={continentes} class="terra" />
      {#if noite}
        <image href={noite} x="0" y="0" width="360" height="180" preserveAspectRatio="none" />
      {/if}
      {#if rota}
        <path d={rota} class="rota" style:stroke={CORES[banda]} />
      {/if}
      {#if mostrarSpots}
        {#each rotasProcurados as r (r.s.indicativo)}
          <path d={r.d} class="rota-dx" />
        {/each}
        {#each spots as s (s.indicativo)}
          {@const p = ponto(s)}
          <circle
            cx={p.x}
            cy={p.y}
            r={s.procurado ? 2.6 : 1.6}
            fill={corFaixa(s.faixa)}
            class="spot"
            class:procurado={s.procurado}
            data-testid="spot-mapa"
          >
            <title>{s.indicativo}{s.pais ? ` · ${s.pais}` : ''}{s.faixa ? ` · ${s.faixa}` : ''}</title>
          </circle>
          {#if s.procurado}
            <text x={p.x + 3.5} y={p.y - 2} class="rotulo procurado">★ {s.indicativo}</text>
          {/if}
        {/each}
      {/if}
      {#each BALIZAS as b (b.indicativo)}
        {@const p = ponto(b.coordenadas)}
        {#if !ativas.has(b.indicativo)}
          <circle cx={p.x} cy={p.y} r="1.3" class="baliza" />
        {/if}
      {/each}
      {#each noAr as n, i (n.khz)}
        {@const p = ponto(n.baliza.coordenadas)}
        <circle cx={p.x} cy={p.y} r={i === banda ? 3 : 2.2} fill={CORES[i]} class="no-ar" />
        <text x={p.x + 3.5} y={p.y + 1.8} class="rotulo" fill={CORES[i]}>{n.baliza.indicativo}</text>
      {/each}
      <circle cx={pontoSol.x} cy={pontoSol.y} r="4" class="sol" />
      {#if local}
        {@const pl = ponto(local)}
        <circle cx={pl.x} cy={pl.y} r="5" class="estacao-halo" />
        <circle cx={pl.x} cy={pl.y} r="2.2" class="estacao" />
      {/if}
    </svg>
    <div class="legenda">
      <span><i class="leg sol"></i>Sol a pino</span>
      <span><i class="leg cinza"></i>Linha cinza</span>
      <span><i class="leg est"></i>{estacao?.indicativo ?? 'Estação'}</span>
      {#if mostrarSpots}
        <span title="Posição aproximada: centro do país do indicativo (cty.dat)">
          <i class="leg dx"></i>Spots dos últimos {MINUTOS_SPOTS} min
        </span>
      {/if}
      <span class="hora">Cálculo local · {instante.toISOString().slice(11, 16)} UTC</span>
    </div>
    {#if local && periodoAqui}
      <div class="aqui" aria-label="Linha cinza na estação">
        <div class="celula">
          <small>Na estação agora</small>
          <strong class="estado {periodoAqui}" data-testid="periodo-estacao">{NOME_PERIODO[periodoAqui]}</strong>
          <span>Sol a {graus.format(alturaAqui ?? 0)}°</span>
        </div>
        {#each janelas.slice(0, 2) as j (j.inicio.getTime())}
          <div class="celula" class:agora={j.inicio <= relogio.agora && relogio.agora < j.fim}>
            <small>Linha cinza · {j.momento}</small>
            <strong class="mono">{hora.format(j.inicio)}–{hora.format(j.fim)}</strong>
            <span>{j.inicio <= relogio.agora && relogio.agora < j.fim ? 'agora' : 'hora local'}</span>
          </div>
        {/each}
        <div class="celula">
          <small>Sol</small>
          {#each proximas as p (p.quando.getTime())}
            <span>{p.tipo === 'nascer' ? 'Nasce' : 'Põe-se'} <strong class="mono">{hora.format(p.quando)}</strong></span>
          {/each}
        </div>
      </div>
    {:else}
      <p class="dica" data-testid="dica-grid">
        Informe o grid locator no cadastro da estação para ver a linha cinza no seu local e a
        distância e o rumo das balizas.
      </p>
    {/if}
  </section>

  <section class="cartao balizas" aria-label="Balizas NCDXF no ar">
      <header>
        <h2>Balizas no ar</h2>
        <span class="marca">NCDXF/IARU</span>
      </header>
      <ul>
        {#each noAr as n, i (n.khz)}
          <li>
            <button
              class:selecionada={i === banda}
              aria-pressed={i === banda}
              onclick={() => (banda = i)}
              data-testid="baliza-{n.khz}"
            >
              <i class="cor" style:background={CORES[i]}></i>
              <span class="freq mono">{(n.khz / 1000).toFixed(3).replace('.', ',')}</span>
              <span class="quem">
                <strong class="mono">{n.baliza.indicativo}</strong>
                <small>{distancia(n.baliza.coordenadas)}</small>
              </span>
              <span class="restam mono">{n.restam} s</span>
            </button>
          </li>
        {/each}
      </ul>
      {#if local}
        {@const longo = caminhoLongo(local, selecionada.baliza.coordenadas)}
        <p class="sub">
          {selecionada.baliza.local}. Caminho longo: {km.format(longo.km)} km,
          {graus.format(longo.rumo)}°. Depois: {selecionada.proxima.indicativo}.
        </p>
      {:else}
        <p class="sub">{selecionada.baliza.local}. Depois: {selecionada.proxima.indicativo}.</p>
      {/if}
      <footer>CW, 10 s cada, de 100 W a 0,1 W · horário do relógio da estação</footer>
  </section>
</div>

<style>
  .mapa-pagina {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 1fr 316px;
    gap: var(--espaco);
  }
  .cartao {
    display: flex;
    flex-direction: column;
    min-height: 0;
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
  .marca {
    padding: 1px 6px;
    border-radius: 6px;
    border: 1px solid var(--borda);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
    color: var(--texto-fraco);
  }
  svg {
    width: 100%;
    margin-top: 8px;
    border-radius: 10px;
    overflow: hidden;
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
  .rota {
    fill: none;
    stroke-width: 1;
    stroke-dasharray: 3 1.5;
  }
  .baliza {
    fill: var(--texto-fraco);
  }
  .spot {
    stroke: var(--fundo);
    stroke-width: 0.4;
    opacity: 0.85;
  }
  .spot.procurado {
    stroke: var(--ambar);
    stroke-width: 0.9;
    opacity: 1;
  }
  .rota-dx {
    fill: none;
    stroke: var(--ambar);
    stroke-width: 0.7;
    opacity: 0.8;
  }
  .rotulo.procurado {
    fill: var(--ambar);
  }
  .alternar {
    min-height: var(--toque);
    padding: 0 12px;
    border: 1px solid var(--borda);
    border-radius: 999px;
    background: none;
    color: var(--texto-suave);
    font: inherit;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }
  .alternar[aria-pressed='true'] {
    border-color: var(--destaque);
    color: var(--destaque);
  }
  .leg.dx {
    background: conic-gradient(#2fd4c4 0 33%, #ffb347 0 66%, #60a5fa 0);
  }
  .no-ar {
    stroke: var(--fundo);
    stroke-width: 0.6;
  }
  .rotulo {
    font: 700 6px var(--fonte-mono);
    paint-order: stroke;
    stroke: var(--fundo);
    stroke-width: 1.6;
  }
  .sol {
    fill: #ffd54a;
    stroke: #fff3b0;
    stroke-width: 1;
  }
  .estacao {
    fill: var(--texto);
    stroke: var(--fundo);
    stroke-width: 0.8;
  }
  .estacao-halo {
    fill: none;
    stroke: var(--texto);
    stroke-width: 0.8;
    opacity: 0.6;
  }
  footer {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 14px;
    margin-top: auto;
    padding-top: 6px;
    font-size: 11px;
    color: var(--texto-fraco);
  }
  .legenda {
    display: flex;
    gap: 14px;
    margin-top: 6px;
    font-size: 12px;
    color: var(--texto-suave);
  }
  .aqui {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin-top: auto;
    padding-top: 8px;
  }
  .celula {
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 6px 10px;
    border-radius: 10px;
    border: 1px solid var(--borda);
    font-size: 12px;
    color: var(--texto-suave);
  }
  .celula small {
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--texto-fraco);
  }
  .celula > strong {
    font-size: 17px;
    color: var(--texto);
  }
  .celula span strong {
    color: var(--texto);
  }
  .celula.agora {
    border-color: var(--ambar);
    background: color-mix(in srgb, var(--ambar) 14%, transparent);
  }
  .hora {
    margin-left: auto;
    color: var(--texto-fraco);
  }
  .leg {
    display: inline-block;
    width: 10px;
    height: 10px;
    margin-right: 5px;
    border-radius: 50%;
    vertical-align: -1px;
  }
  .leg.sol {
    background: #ffd54a;
  }
  .leg.cinza {
    border-radius: 2px;
    background: linear-gradient(90deg, #ffb34766, #03081499);
  }
  .leg.est {
    background: var(--texto);
  }
  .celula > .estado.dia {
    color: #ffd54a;
  }
  .celula > .estado.linha-cinza {
    color: var(--ambar);
  }
  .celula > .estado.noite {
    color: #8fb4ff;
  }
  .sub {
    margin: 4px 0 0;
    font-size: 12px;
    color: var(--texto-suave);
  }
  .dica {
    margin: auto 0 0;
    font-size: 13px;
    color: var(--texto-suave);
  }
  .balizas {
    flex: 1;
  }
  .balizas ul {
    margin: 6px 0 0;
    padding: 0;
    list-style: none;
  }
  .balizas button {
    display: grid;
    grid-template-columns: 8px 52px 1fr auto;
    align-items: center;
    gap: 8px;
    width: 100%;
    min-height: var(--toque);
    padding: 2px 8px;
    border: 1px solid transparent;
    border-radius: 8px;
    background: none;
    color: var(--texto);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .balizas button.selecionada {
    border-color: var(--borda);
    background: color-mix(in srgb, var(--destaque) 8%, transparent);
  }
  .cor {
    width: 8px;
    height: 8px;
    border-radius: 50%;
  }
  .freq {
    font-size: 13px;
    color: var(--texto-suave);
  }
  .quem {
    display: flex;
    flex-direction: column;
    line-height: 1.2;
  }
  .quem strong {
    font-size: 15px;
  }
  .quem small {
    font-size: 11px;
    color: var(--texto-suave);
  }
  .restam {
    font-size: 12px;
    color: var(--texto-fraco);
  }
</style>
