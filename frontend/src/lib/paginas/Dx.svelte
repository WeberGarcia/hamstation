<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  DX Monitor (Fase 4, entrega 4a): spots do DX Cluster ao vivo, com o estado
  da conexão. Os spots vêm de terceiros pela internet; o texto aparece como
  chegou (já limpo e cortado pelo backend), sem interpretar HTML.
-->
<script lang="ts" module>
  // A aba escolhida continua valendo ao sair e voltar para a página.
  let aba = $state<'spots' | 'ouvido' | 'atividade' | 'procurados'>('spots');
</script>

<script lang="ts">
  import AtividadeDx from './AtividadeDx.svelte';
  import OuvidoDx from './OuvidoDx.svelte';
  import ProcuradosDx from './ProcuradosDx.svelte';
  import type { Estacao } from '../tipos';
  import {
    CONTINENTES,
    FAIXAS_HF,
    GRUPOS_MODO,
    NOME_CONTINENTE,
    SEM_FILTRO,
    alternar,
    chaveSpot,
    contarRecentes,
    corFaixa,
    filtrosAtivos,
    formatarKhz,
    motivoProcurado,
    type FiltrosDx,
  } from '../dx';
  import { dx } from '../dx.svelte';
  import { relogio } from '../relogio.svelte';
  import { tempoReal } from '../tempoReal.svelte';

  let { estacao }: { estacao: Estacao | null } = $props();

  const estado = $derived(dx.estado);
  const simulado = $derived(tempoReal.ultimo('dx.estado')?.natureza === 'simulado');
  const naUltimaHora = $derived(contarRecentes(dx.spots, relogio.agora));
  // Horário em que o último spot chegou à estação (o do cluster só tem minutos).
  const ultimoSpot = $derived(tempoReal.ultimo('dx.spot')?.obtido_em ?? estado?.ultimo_spot_em);

  type Grupo = keyof FiltrosDx;
  let aberto = $state<Grupo | null>(null);
  const f = $derived(dx.filtros);

  const GRUPOS: { id: Grupo; titulo: string; opcoes: { id: string; nome: string }[] }[] = [
    { id: 'faixas', titulo: 'Bandas', opcoes: FAIXAS_HF.map((b) => ({ id: b, nome: b })) },
    { id: 'modos', titulo: 'Modos', opcoes: GRUPOS_MODO },
    {
      id: 'continentes',
      titulo: 'Continente do DX',
      opcoes: CONTINENTES.map((c) => ({ id: c, nome: NOME_CONTINENTE[c] })),
    },
    {
      id: 'continentesSpotter',
      titulo: 'Ouvido em',
      opcoes: CONTINENTES.map((c) => ({ id: c, nome: NOME_CONTINENTE[c] })),
    },
  ];

  function resumo(g: (typeof GRUPOS)[number]): string {
    const escolhidos = f[g.id] as string[];
    if (!escolhidos.length) return g.id === 'continentesSpotter' ? 'qualquer lugar' : 'todos';
    if (g.id === 'faixas' || g.id === 'continentes' || g.id === 'continentesSpotter') {
      return escolhidos.join(', ');
    }
    return g.opcoes.filter((o) => escolhidos.includes(o.id)).map((o) => o.nome).join(', ');
  }

  function alternarOpcao(grupo: Grupo, valor: string) {
    dx.definirFiltros({ ...f, [grupo]: alternar(f[grupo] as string[], valor) });
  }

  const utc = (iso: string) => new Date(iso).toISOString().slice(11, 16);

  function haQuanto(iso: string | null | undefined): string {
    if (!iso) return '—';
    const s = Math.max(0, Math.round((relogio.agora.getTime() - new Date(iso).getTime()) / 1000));
    if (s < 60) return `há ${s} s`;
    if (s < 3600) return `há ${Math.floor(s / 60)} min`;
    return `às ${utc(iso)} UTC`;
  }
</script>

<div class="dx-pagina">
  <section class="cartao estado" aria-label="Conexão com o DX Cluster">
    {#if estado}
      <span class="ponto" class:ok={estado.conectado}></span>
      <div class="conexao">
        {#if estado.conectado}
          <strong data-testid="dx-conexao">Conectado a {estado.endereco}</strong>
          <small>
            desde {estado.conectado_desde ? utc(estado.conectado_desde) : '—'} UTC · último spot
            <span data-testid="dx-ultimo">{haQuanto(ultimoSpot)}</span>
          </small>
        {:else}
          <strong data-testid="dx-conexao">Sem conexão com {estado.endereco}</strong>
          <small>{estado.erro ?? 'conectando…'} · tentando de novo</small>
        {/if}
      </div>
    {:else}
      <span class="ponto"></span>
      <div class="conexao">
        <strong data-testid="dx-conexao">DX Cluster</strong>
        <small>aguardando o módulo DX</small>
      </div>
    {/if}
    <div class="abas" role="tablist" aria-label="Visão do DX">
      <button role="tab" aria-selected={aba === 'spots'} onclick={() => (aba = 'spots')}>Spots</button>
      <button role="tab" aria-selected={aba === 'ouvido'} onclick={() => (aba = 'ouvido')}>
        Quem me ouviu
      </button>
      <button role="tab" aria-selected={aba === 'atividade'} onclick={() => (aba = 'atividade')}>
        Atividade
      </button>
      <button
        role="tab"
        aria-selected={aba === 'procurados'}
        onclick={() => (aba = 'procurados')}
        data-testid="aba-procurados"
      >
        Procurados
      </button>
    </div>
    <div class="numero">
      <strong class="mono" data-testid="dx-ultima-hora">{naUltimaHora}</strong>
      <small>spots na última hora</small>
    </div>
    {#if simulado}<span class="marca simulado">SIMULADO</span>{/if}
  </section>

  {#if aba === 'ouvido'}
    <OuvidoDx indicativo={estacao?.indicativo ?? ''} grid={estacao?.grid_locator ?? null} />
  {:else if aba === 'atividade'}
    <AtividadeDx />
  {:else if aba === 'procurados'}
    <ProcuradosDx />
  {:else}
  <section class="cartao lista" aria-label="Spots de DX">
    <div class="filtros" role="toolbar" aria-label="Filtros dos spots">
      {#each GRUPOS as g (g.id)}
        <button
          class="filtro"
          class:ativo={(f[g.id] as string[]).length > 0}
          aria-expanded={aberto === g.id}
          onclick={() => (aberto = aberto === g.id ? null : g.id)}
          data-testid="filtro-{g.id}"
        >
          <small>{g.titulo}</small>
          <span>{resumo(g)}</span>
        </button>
      {/each}
      <div class="contagem">
        <strong class="mono" data-testid="dx-contagem">{dx.filtrados.length}</strong>
        <small>de {dx.spots.length}</small>
      </div>
      {#if filtrosAtivos(f)}
        <button class="limpar" onclick={() => dx.definirFiltros({ ...SEM_FILTRO })}>Limpar</button>
      {/if}
    </div>
    {#if aberto}
      {@const g = GRUPOS.find((x) => x.id === aberto)!}
      <div class="painel-filtro" role="group" aria-label={g.titulo}>
        {#each g.opcoes as o (o.id)}
          <button
            class="opcao"
            aria-pressed={(f[g.id] as string[]).includes(o.id)}
            onclick={() => alternarOpcao(g.id, o.id)}
            style:--cor={g.id === 'faixas' ? corFaixa(o.id) : 'var(--destaque)'}
          >
            {o.nome}
          </button>
        {/each}
        <button class="opcao fechar" onclick={() => (aberto = null)}>Pronto</button>
      </div>
    {/if}
    {#if dx.filtrados.length}
      <div class="rolagem">
        <table>
          <thead>
            <tr>
              <th scope="col">UTC</th>
              <th scope="col" class="num">kHz</th>
              <th scope="col">Indicativo</th>
              <th scope="col">País</th>
              <th scope="col">Banda</th>
              <th scope="col">Modo</th>
              <th scope="col">Comentário</th>
              <th scope="col">Spotter</th>
            </tr>
          </thead>
          <tbody>
            {#each dx.filtrados as s (chaveSpot(s))}
              {@const motivo = motivoProcurado(s, dx.procurados)}
              <tr data-testid="spot" class:procurado={motivo}>
                <td class="mono suave">{utc(s.hora)}</td>
                <td class="mono num">{formatarKhz(s.khz)}</td>
                <td class="mono indicativo" title={motivo ? `Procurado: ${motivo}` : undefined}>
                  {#if motivo}<span class="estrela" aria-hidden="true">★</span>{/if}{s.indicativo}
                </td>
                <td class="pais" title={s.pais ?? 'país desconhecido'}>
                  {#if s.continente}<span class="cont">{s.continente}</span>{/if}
                  {s.pais ?? '—'}
                </td>
                <td>
                  {#if s.faixa}
                    <span class="faixa" style:--cor={corFaixa(s.faixa)}>{s.faixa}</span>
                  {:else}
                    <span class="suave">—</span>
                  {/if}
                </td>
                <td
                  class="modo"
                  class:estimado={s.modo_estimado}
                  title={s.modo_estimado ? 'Modo estimado pela frequência' : 'Modo informado no spot'}
                >
                  {s.modo ?? '—'}
                </td>
                <td class="comentario">{s.comentario}</td>
                <td class="mono suave spotter">
                  {s.spotter}{#if s.continente_spotter}<span class="cont">{s.continente_spotter}</span>{/if}{#if s.skimmer}<span
                      class="cont rbn"
                      title="Spot automático de skimmer (RBN)">RBN</span
                    >{/if}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {:else}
      <p class="vazio">
        {#if !dx.carregado}
          Carregando os spots guardados…
        {:else if dx.spots.length}
          Nenhum spot com estes filtros.
        {:else}
          Aguardando spots do DX Cluster…
        {/if}
      </p>
    {/if}
    <footer>
      Fonte: {estado ? `DX Cluster ${estado.endereco.split(':')[0]}` : 'DX Cluster'} · login com o
      indicativo da estação · modo em itálico = estimado pela frequência · países:
      {estado?.versao_cty ? `cty.dat de AD1C (${estado.versao_cty})` : 'aguardando o cty.dat de AD1C'}
    </footer>
  </section>
  {/if}
</div>

<style>
  .dx-pagina {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 8px var(--espaco) var(--espaco);
  }
  .cartao {
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: linear-gradient(180deg, var(--fundo-cartao), var(--fundo-elevado));
  }
  .estado {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 10px 16px;
  }
  .ponto {
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: var(--perigo);
    box-shadow: 0 0 0 4px color-mix(in srgb, var(--perigo) 20%, transparent);
  }
  .ponto.ok {
    background: var(--ok);
    box-shadow: 0 0 0 4px color-mix(in srgb, var(--ok) 20%, transparent);
  }
  .conexao,
  .numero {
    display: flex;
    flex-direction: column;
    line-height: 1.25;
  }
  .conexao {
    margin-right: auto;
  }
  .conexao strong {
    font-size: 16px;
  }
  .numero {
    min-width: 120px;
    text-align: right;
  }
  .numero strong {
    font-size: 18px;
  }
  small {
    font-size: 12px;
    color: var(--texto-suave);
  }
  .lista {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    padding: 4px 6px 8px;
  }
  .rolagem {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 14px;
  }
  thead th {
    position: sticky;
    top: 0;
    z-index: 1;
    padding: 8px 10px;
    background: var(--fundo-cartao);
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    text-align: left;
    color: var(--texto-suave);
    border-bottom: 1px solid var(--borda);
  }
  td {
    padding: 6px 10px;
    border-bottom: 1px solid color-mix(in srgb, var(--borda) 60%, transparent);
    white-space: nowrap;
  }
  tbody tr {
    animation: chegou 2.5s ease-out;
  }
  @keyframes chegou {
    from {
      background: color-mix(in srgb, var(--destaque) 22%, transparent);
    }
    to {
      background: transparent;
    }
  }
  .num {
    text-align: right;
  }
  tr.procurado td {
    background: color-mix(in srgb, var(--ambar) 12%, transparent);
  }
  tr.procurado .indicativo {
    color: var(--ambar);
  }
  .estrela {
    margin-right: 4px;
    font-size: 14px;
  }
  .suave {
    color: var(--texto-suave);
  }
  .indicativo {
    font-size: 16px;
    font-weight: 700;
  }
  .faixa {
    display: inline-block;
    min-width: 48px;
    padding: 1px 8px;
    border-radius: 999px;
    border: 1px solid var(--cor);
    color: var(--cor);
    background: color-mix(in srgb, var(--cor) 12%, transparent);
    font-size: 12px;
    font-weight: 700;
    text-align: center;
  }
  .modo {
    font-weight: 600;
  }
  .modo.estimado {
    font-style: italic;
    font-weight: 400;
    color: var(--texto-suave);
  }
  .comentario {
    max-width: 200px;
    overflow: hidden;
    text-overflow: ellipsis;
    color: var(--texto-suave);
  }
  .filtros {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 4px 4px 6px;
  }
  .filtro {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    justify-content: center;
    min-width: 0;
    flex: 1;
    min-height: var(--toque);
    padding: 2px 12px;
    border: 1px solid var(--borda);
    border-radius: 10px;
    background: var(--fundo-elevado);
    color: var(--texto);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .filtro span {
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: 14px;
    font-weight: 600;
  }
  .filtro small {
    font-size: 10px;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--texto-fraco);
  }
  .filtro.ativo {
    border-color: var(--destaque);
  }
  .filtro.ativo span {
    color: var(--destaque);
  }
  .filtro[aria-expanded='true'] {
    background: color-mix(in srgb, var(--destaque) 10%, var(--fundo-elevado));
  }
  .contagem {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    min-width: 64px;
    line-height: 1.2;
  }
  .contagem strong {
    font-size: 18px;
  }
  .limpar {
    min-height: var(--toque);
    padding: 0 14px;
    border: 1px solid var(--borda);
    border-radius: 10px;
    background: none;
    color: var(--texto-suave);
    font: inherit;
    cursor: pointer;
  }
  .painel-filtro {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 0 4px 6px;
    padding: 8px;
    border: 1px solid var(--borda);
    border-radius: 12px;
    background: var(--fundo-elevado);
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
    border-color: var(--cor);
    color: var(--cor);
    background: color-mix(in srgb, var(--cor) 14%, transparent);
  }
  .opcao.fechar {
    margin-left: auto;
    color: var(--texto);
  }
  .pais {
    max-width: 170px;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .cont {
    display: inline-block;
    margin: 0 6px 0 0;
    padding: 0 4px;
    border-radius: 4px;
    border: 1px solid var(--borda);
    font-family: var(--fonte-mono);
    font-size: 10px;
    color: var(--texto-suave);
    vertical-align: 1px;
  }
  .spotter .cont {
    margin: 0 0 0 6px;
  }
  .cont.rbn {
    border-color: var(--destaque);
    color: var(--destaque);
  }
  .abas {
    display: flex;
    gap: 4px;
    margin: 0 8px;
    padding: 3px;
    border-radius: 12px;
    border: 1px solid var(--borda);
    background: var(--fundo-elevado);
  }
  .abas button {
    min-width: 84px;
    min-height: 40px;
    padding: 0 12px;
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
  .vazio {
    margin: auto;
    color: var(--texto-fraco);
  }
  footer {
    padding: 6px 10px 0;
    font-size: 11px;
    color: var(--texto-fraco);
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
  @media (prefers-reduced-motion: reduce) {
    tbody tr {
      animation: none;
    }
  }
</style>
