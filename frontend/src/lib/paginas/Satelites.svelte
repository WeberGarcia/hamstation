<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Satélites (Fase 5, entregas 5c e 5d): próximas passagens dos satélites de
  radioamador sobre a estação, gráfico polar do céu e, durante a passagem,
  azimute, elevação, distância e as frequências já corrigidas pelo Doppler.
  Aba Mapa: onde cada satélite está, o alcance e o rastro.
  Órbitas do CelesTrak (SGP4 no servidor da estação); frequências do SatNOGS DB.
-->
<script lang="ts" module>
  // A aba escolhida continua valendo ao sair e voltar para a página.
  let aba = $state<'passagens' | 'mapa'>('passagens');
</script>

<script lang="ts">
  import { onMount } from 'svelte';

  import { api } from '../api';
  import MapaSatelites from './MapaSatelites.svelte';
  import { relogio } from '../relogio.svelte';
  import {
    centro,
    contagem,
    doppler,
    duracao,
    formatarDoppler,
    mhz,
    polar,
    pontoCardeal,
    rxCorrigida,
    txCorrigida,
  } from '../satelites';
  import { tempoReal } from '../tempoReal.svelte';
  import type {
    Estacao,
    PassagemSatelite,
    PassagensSatelites,
    PontoTrajeto,
    PosicoesSatelites,
    PreferenciasSatelites,
    Transmissor,
  } from '../tipos';

  let { estacao }: { estacao: Estacao | null } = $props();

  const fuso = $derived(estacao?.fuso_horario ?? 'America/Sao_Paulo');
  const msg = $derived(tempoReal.ultimo<PassagensSatelites>('satelites.passagens'));
  const dados = $derived(msg?.dados);
  const msgPos = $derived(tempoReal.ultimo<PosicoesSatelites>('satelites.posicoes'));
  const posicoes = $derived(new Map((msgPos?.dados.satelites ?? []).map((p) => [p.norad, p])));

  let preferencias = $state<PreferenciasSatelites | null>(null);
  let filtro = $state<'favoritos' | 'todos'>('favoritos');
  let escolhida = $state<string | null>(null);
  let trajeto = $state<PontoTrajeto[]>([]);
  let erro = $state('');
  let transmissoresAtual = $state<Transmissor[]>([]);
  let noradMapa = $state<number | null>(null);

  const ELEVACOES = [0, 10, 20, 30];
  const NOME_TIPO = { transponder: 'Transponder', repetidora: 'Repetidora', baliza: 'Baliza' };
  /** Frequências de referência para o Doppler (meio das subfaixas de satélite). */
  const REFERENCIAS = [
    { nome: '2 m', hz: 145_900_000 },
    { nome: '70 cm', hz: 435_500_000 },
  ];

  const favoritos = $derived(new Set(preferencias?.favoritos ?? []));
  const lista = $derived(
    (dados?.passagens ?? [])
      .filter((p) => Date.parse(p.los) > relogio.agora.getTime())
      .filter((p) => filtro === 'todos' || favoritos.has(p.norad)),
  );
  const chave = (p: PassagemSatelite) => `${p.norad}@${p.aos}`;
  const atual = $derived(lista.find((p) => chave(p) === escolhida) ?? lista[0] ?? null);
  const posicao = $derived(atual ? posicoes.get(atual.norad) : undefined);
  const noAr = $derived(
    atual != null && Date.parse(atual.aos) <= relogio.agora.getTime() && relogio.agora.getTime() < Date.parse(atual.los),
  );
  const visiveis = $derived(
    [...posicoes.values()].filter((p) => p.elevacao > 0).length,
  );
  const infos = $derived(new Map((dados?.satelites ?? []).map((s) => [s.norad, s])));
  const noMapa = $derived(
    (dados?.satelites ?? []).filter((s) => filtro === 'todos' || favoritos.has(s.norad)),
  );
  // Até 3 frequências: as de voz (repetidora e transponder) primeiro.
  const principais = $derived(transmissoresAtual.slice(0, 3));
  const velhos = $derived((dados?.satelites ?? []).filter((s) => s.elementos_velhos).length);

  const hora = $derived(
    new Intl.DateTimeFormat('pt-BR', { timeZone: fuso, hour: '2-digit', minute: '2-digit' }),
  );
  const diaHora = $derived(
    new Intl.DateTimeFormat('pt-BR', {
      timeZone: fuso,
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    }),
  );
  const zero = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });

  const RAIO = 110;
  const caminho = $derived(
    trajeto
      .map((t, i) => {
        const { x, y } = polar(t.azimute, t.elevacao, RAIO);
        return `${i ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' '),
  );
  const inicio = $derived(trajeto.length ? polar(trajeto[0].azimute, 0, RAIO) : null);
  const marcador = $derived(
    noAr && posicao && posicao.elevacao >= 0 ? polar(posicao.azimute, posicao.elevacao, RAIO) : null,
  );

  // Trajeto da passagem escolhida (pedido ao servidor, que tem as órbitas).
  $effect(() => {
    const p = atual;
    if (!p) {
      trajeto = [];
      return;
    }
    let cancelado = false;
    api
      .trajeto(p.norad, p.aos, p.los)
      .then((t) => {
        if (!cancelado) trajeto = t;
      })
      .catch(() => {
        if (!cancelado) trajeto = [];
      });
    return () => {
      cancelado = true;
    };
  });

  // Frequências do satélite escolhido (SatNOGS, guardadas no servidor).
  $effect(() => {
    const norad = atual?.norad;
    if (norad == null) {
      transmissoresAtual = [];
      return;
    }
    let cancelado = false;
    api
      .transmissores(norad)
      .then((t) => {
        if (!cancelado) transmissoresAtual = t;
      })
      .catch(() => {
        if (!cancelado) transmissoresAtual = [];
      });
    return () => {
      cancelado = true;
    };
  });

  onMount(() => {
    api
      .preferenciasSatelites()
      .then((p) => (preferencias = p))
      .catch((e: Error) => (erro = e.message));
  });

  async function salvar(novas: PreferenciasSatelites) {
    const antes = preferencias;
    preferencias = novas;
    try {
      preferencias = await api.salvarPreferenciasSatelites(novas);
      erro = '';
    } catch (e) {
      preferencias = antes;
      erro = (e as Error).message;
    }
  }

  function alternarFavorito(norad: number) {
    if (!preferencias) return;
    const lista = favoritos.has(norad)
      ? preferencias.favoritos.filter((n) => n !== norad)
      : [...preferencias.favoritos, norad];
    salvar({ ...preferencias, favoritos: lista });
  }

  function proximaElevacao() {
    if (!preferencias) return;
    const i = ELEVACOES.indexOf(preferencias.elevacao_minima);
    salvar({ ...preferencias, elevacao_minima: ELEVACOES[(i + 1) % ELEVACOES.length] });
  }
</script>

<div class="satelites-pagina">
  {#if !estacao?.grid_locator}
    <section class="cartao vazio" data-testid="satelites-sem-grid">
      <h2>Informe o grid locator da estação</h2>
      <p>As passagens são calculadas para o seu local. Cadastre o grid locator em Configurações.</p>
    </section>
  {:else if !dados}
    <section class="cartao vazio" data-testid="satelites-aguardando">
      <h2>Aguardando as órbitas</h2>
      <p>Os elementos orbitais vêm do CelesTrak. Confira a internet em Fontes de dados.</p>
    </section>
  {:else}
    <div class="barra">
      <div class="abas" role="tablist" aria-label="Visão dos satélites">
        <button role="tab" aria-selected={aba === 'passagens'} onclick={() => (aba = 'passagens')}>
          Passagens
        </button>
        <button role="tab" aria-selected={aba === 'mapa'} onclick={() => (aba = 'mapa')}>Mapa</button>
      </div>
      <small data-testid="satelites-visiveis">{visiveis} no céu agora</small>
      <div class="opcoes" role="group" aria-label="Quais satélites">
        <button
          class="opcao"
          aria-pressed={filtro === 'favoritos'}
          onclick={() => (filtro = 'favoritos')}>Favoritos</button
        >
        <button class="opcao" aria-pressed={filtro === 'todos'} onclick={() => (filtro = 'todos')}
          >Todos</button
        >
        <button
          class="opcao"
          data-testid="satelites-elevacao"
          aria-label="Elevação mínima {preferencias?.elevacao_minima ?? dados.elevacao_minima} graus"
          onclick={proximaElevacao}
          disabled={!preferencias}
        >
          ≥ {preferencias?.elevacao_minima ?? dados.elevacao_minima}°
        </button>
      </div>
    </div>

    {#if aba === 'mapa'}
      <div class="mapa-area">
        <MapaSatelites
          {estacao}
          satelites={noMapa}
          {posicoes}
          escolhido={noradMapa ?? atual?.norad ?? null}
          aoEscolher={(n) => (noradMapa = n)}
        />
      </div>
    {:else}
      <section class="cartao lista" aria-label="Próximas passagens">
        <header>
          <h2>Próximas passagens · {dados.janela_h} h</h2>
        </header>
        {#if lista.length}
          <div class="rolagem">
            <table>
              <thead>
                <tr>
                  <th class="estrela-col"><span class="oculto">Favorito</span></th>
                  <th>Satélite</th>
                  <th>Início</th>
                  <th>Máx.</th>
                  <th>Direção</th>
                  <th>Duração</th>
                </tr>
              </thead>
              <tbody>
                {#each lista as p (chave(p))}
                  {@const quando = contagem(p.aos, p.los, relogio.agora.getTime())}
                  <tr
                    class:selecionada={atual && chave(atual) === chave(p)}
                    class:no-ar={quando === 'agora'}
                    data-testid="satelite-passagem"
                    onclick={() => (escolhida = chave(p))}
                  >
                    <td class="estrela-col">
                      <button
                        class="estrela"
                        aria-pressed={favoritos.has(p.norad)}
                        aria-label={favoritos.has(p.norad)
                          ? `Tirar ${p.nome} dos favoritos`
                          : `Pôr ${p.nome} nos favoritos`}
                        onclick={(e) => {
                          e.stopPropagation();
                          alternarFavorito(p.norad);
                        }}>{favoritos.has(p.norad) ? '★' : '☆'}</button
                      >
                    </td>
                    <td class="nome">
                      {p.nome}
                      {#each infos.get(p.norad)?.modos ?? [] as m (m)}
                        <span class="modo">{m}</span>
                      {/each}
                    </td>
                    <td>
                      <strong>{hora.format(new Date(p.aos))}</strong>
                      <small class:agora={quando === 'agora'}>{quando}</small>
                    </td>
                    <td>
                      <span class="elev" style:--elev={p.elevacao_max / 90}>
                        {zero.format(p.elevacao_max)}°
                      </span>
                    </td>
                    <td>{pontoCardeal(p.azimute_aos)} → {pontoCardeal(p.azimute_los)}</td>
                    <td>{duracao(p.duracao_s)}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        {:else}
          <p class="nada" data-testid="satelites-nenhuma">
            {filtro === 'favoritos'
              ? 'Nenhuma passagem de favorito nas próximas horas. Veja Todos e toque na estrela para escolher.'
              : 'Nenhuma passagem acima da elevação mínima nas próximas horas.'}
          </p>
        {/if}
      </section>

      <section class="cartao ceu" aria-label="Passagem escolhida">
        <header>
          <h2>{atual?.nome ?? 'Céu da estação'}</h2>
        </header>
        <svg viewBox="-128 -128 256 256" role="img" aria-label="Gráfico polar da passagem">
          {#each [0, 30, 60] as e (e)}
            <circle r={(RAIO * (90 - e)) / 90} class="anel" />
            {#if e}<text x="3" y={-(RAIO * (90 - e)) / 90 + 10} class="grau">{e}°</text>{/if}
          {/each}
          <line x1={-RAIO} x2={RAIO} y1="0" y2="0" class="eixo" />
          <line y1={-RAIO} y2={RAIO} x1="0" x2="0" class="eixo" />
          <text y={-RAIO - 5} class="cardeal">N</text>
          <text x={RAIO + 9} y="4" class="cardeal">L</text>
          <text y={RAIO + 13} class="cardeal">S</text>
          <text x={-RAIO - 9} y="4" class="cardeal">O</text>
          {#if caminho}
            <path d={caminho} class="trajeto" data-testid="satelites-trajeto" />
            {#if inicio}<circle cx={inicio.x} cy={inicio.y} r="4" class="inicio" />{/if}
          {/if}
          {#if marcador}
            <circle cx={marcador.x} cy={marcador.y} r="7" class="agora-ponto" />
          {/if}
        </svg>
        {#if atual}
          {#if noAr && posicao}
            <dl data-testid="satelites-ao-vivo">
              <div>
                <dt>Azimute</dt>
                <dd>{zero.format(posicao.azimute)}° {pontoCardeal(posicao.azimute)}</dd>
              </div>
              <div><dt>Elevação</dt><dd>{zero.format(posicao.elevacao)}°</dd></div>
              <div><dt>Distância</dt><dd>{zero.format(posicao.distancia_km)} km</dd></div>
              {#if !principais.length}
                {#each REFERENCIAS as r (r.nome)}
                  <div>
                    <dt>Doppler {r.nome}</dt>
                    <dd>{formatarDoppler(doppler(r.hz, posicao.velocidade_radial_km_s))}</dd>
                  </div>
                {/each}
              {/if}
            </dl>
          {:else}
            <dl data-testid="satelites-resumo">
              <div>
                <dt>Início</dt>
                <dd>
                  {hora.format(new Date(atual.aos))} <small>{pontoCardeal(atual.azimute_aos)}</small>
                </dd>
              </div>
              <div>
                <dt>Máximo</dt>
                <dd>
                  {zero.format(atual.elevacao_max)}° <small>{hora.format(new Date(atual.tca))}</small>
                </dd>
              </div>
              <div>
                <dt>Fim</dt>
                <dd>
                  {hora.format(new Date(atual.los))} <small>{pontoCardeal(atual.azimute_los)}</small>
                </dd>
              </div>
            </dl>
          {/if}
          {#if principais.length}
            {@const vr = noAr && posicao ? posicao.velocidade_radial_km_s : null}
            <ul class="freqs" data-testid="satelites-frequencias">
              {#each principais as t, i (i)}
                {@const desce = centro(t.descida_min, t.descida_max)}
                {@const sobe = t.subida_min ? centro(t.subida_min, t.subida_max) : null}
                <li
                  title={t.sem_coordenacao
                    ? `${t.descricao}. Sem coordenação de frequência da IARU (SatNOGS).`
                    : t.descricao}
                >
                  <small>
                    {NOME_TIPO[t.tipo]}{t.modo ? ` ${t.modo}` : ''}
                    {#if t.sem_coordenacao}<span class="aviso-coord">não coord.</span>{/if}
                  </small>
                  <span>
                    <b>↓</b>
                    <strong class="mono">{mhz(vr == null ? desce : rxCorrigida(desce, vr))}</strong>
                  </span>
                  {#if sobe}
                    <span>
                      <b>↑</b>
                      <strong class="mono">{mhz(vr == null ? sobe : txCorrigida(sobe, vr))}</strong>
                    </span>
                  {/if}
                </li>
              {/each}
            </ul>
            <small class="nota">
              {vr == null
                ? 'Frequências nominais, em MHz.'
                : 'Em MHz, já corrigidas pelo Doppler: ↓ ouvir, ↑ transmitir.'}
            </small>
          {/if}
        {/if}
      </section>
    {/if}
  {/if}

  <p class="credito" data-testid="satelites-credito">
    {dados?.credito ?? 'Órbitas: CelesTrak (celestrak.org)'}
    {#if dados?.obtido_em}· obtidas em {diaHora.format(new Date(dados.obtido_em))}{/if}
    {#if dados?.credito_frequencias}· {dados.credito_frequencias}{/if}
    {#if velhos}<span class="velho"> · {velhos} com elementos de mais de 7 dias</span>{/if}
    {#if erro}<span class="velho"> · {erro}</span>{/if}
  </p>
</div>

<style>
  .satelites-pagina {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: minmax(0, 1fr) 340px;
    grid-template-rows: auto minmax(0, 1fr) auto;
    gap: 8px var(--espaco);
    padding: 8px var(--espaco) 4px;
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
  .vazio {
    grid-column: 1 / -1;
    align-items: center;
    justify-content: center;
    gap: 8px;
    text-align: center;
    color: var(--texto-suave);
  }
  .vazio h2 {
    font-size: 22px;
    color: var(--texto);
    text-transform: none;
    letter-spacing: 0;
    margin: 0;
  }
  header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 4px;
  }
  h2 {
    margin: 0 auto 0 0;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--texto-suave);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  small {
    font-size: 12px;
    color: var(--texto-suave);
  }
  .barra {
    grid-column: 1 / -1;
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .barra > small {
    margin-right: auto;
  }
  .abas {
    display: flex;
    gap: 6px;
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
  .mapa-area {
    grid-column: 1 / -1;
    display: flex;
    min-height: 0;
  }
  .opcoes {
    display: flex;
    gap: 6px;
  }
  .modo {
    margin-left: 6px;
    padding: 1px 5px;
    border-radius: 5px;
    border: 1px solid var(--borda);
    font-size: 10px;
    font-weight: 700;
    color: var(--texto-suave);
    vertical-align: 2px;
  }
  .freqs {
    list-style: none;
    margin: 6px 0 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .freqs li {
    display: grid;
    grid-template-columns: 1fr auto auto;
    align-items: baseline;
    gap: 10px;
    padding: 3px 8px;
    border-radius: 8px;
    border: 1px solid var(--borda);
  }
  .freqs small {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .freqs b {
    color: var(--destaque);
  }
  .freqs strong {
    font-size: 15px;
  }
  .aviso-coord {
    margin-left: 4px;
    color: var(--ambar);
    font-size: 10px;
  }
  .nota {
    margin-top: 2px;
    font-size: 11px;
  }
  .opcao {
    min-height: var(--toque);
    min-width: 64px;
    padding: 0 14px;
    border: 1px solid var(--borda);
    border-radius: 999px;
    background: none;
    color: var(--texto-suave);
    font: inherit;
    font-weight: 600;
    cursor: pointer;
  }
  .opcao[aria-pressed='true'] {
    border-color: var(--destaque);
    color: var(--destaque);
    background: color-mix(in srgb, var(--destaque) 14%, transparent);
  }
  .rolagem {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-variant-numeric: tabular-nums;
  }
  th {
    position: sticky;
    top: 0;
    background: var(--fundo-cartao);
    text-align: left;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--texto-fraco);
    padding: 0 6px 4px;
  }
  td {
    padding: 0 6px;
    height: 48px;
    border-top: 1px solid var(--borda);
    font-size: 15px;
    white-space: nowrap;
  }
  td small {
    margin-left: 6px;
  }
  tr {
    cursor: pointer;
  }
  tr.selecionada td {
    background: color-mix(in srgb, var(--destaque) 10%, transparent);
  }
  .nome {
    font-weight: 600;
    max-width: 230px;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .agora {
    color: var(--ok);
    font-weight: 700;
  }
  .estrela-col {
    width: 48px;
    padding: 0;
  }
  .estrela {
    width: 48px;
    height: 48px;
    border: none;
    background: none;
    color: var(--texto-fraco);
    font-size: 22px;
    cursor: pointer;
  }
  .estrela[aria-pressed='true'] {
    color: var(--ambar);
  }
  .elev {
    display: inline-block;
    min-width: 44px;
    padding: 2px 6px;
    border-radius: 6px;
    font-weight: 700;
    background: color-mix(in srgb, var(--destaque) calc(var(--elev) * 60%), transparent);
  }
  .nada {
    margin: auto;
    max-width: 420px;
    text-align: center;
    color: var(--texto-suave);
  }
  .oculto {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  .ceu svg {
    flex: 1;
    min-height: 0;
    width: 100%;
  }
  .anel {
    fill: none;
    stroke: var(--borda);
  }
  .eixo {
    stroke: var(--borda);
    stroke-dasharray: 2 4;
  }
  .grau {
    fill: var(--texto-fraco);
    font-size: 9px;
  }
  .cardeal {
    fill: var(--texto-suave);
    font-size: 12px;
    font-weight: 700;
    text-anchor: middle;
  }
  .trajeto {
    fill: none;
    stroke: var(--destaque);
    stroke-width: 3;
    stroke-linecap: round;
  }
  .inicio {
    fill: var(--destaque);
  }
  .agora-ponto {
    fill: var(--ok);
    stroke: var(--fundo-cartao);
    stroke-width: 2;
  }
  dl {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 6px;
    margin: 6px 0 0;
  }
  dl div {
    padding: 4px 8px;
    border-radius: 10px;
    border: 1px solid var(--borda);
  }
  dt {
    white-space: nowrap;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--texto-fraco);
  }
  dd {
    margin: 0;
    font-size: 15px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .credito {
    grid-column: 1 / -1;
    margin: 0;
    font-size: 12px;
    color: var(--texto-fraco);
  }
  .velho {
    color: var(--ambar);
  }
</style>
