<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Redes Digitais (Fase 5, entrega 5e): últimos ouvidos da BrandMeister, ao
  vivo. A estação guarda só o que interessa ao operador (país, talkgroups e
  indicativos escolhidos) e mostra quem está no ar agora, as últimas
  chamadas e os talkgroups mais movimentados da última hora. Só leitura.
-->
<script lang="ts">
  import { onMount } from 'svelte';

  import { api } from '../api';
  import Botao from '../components/Botao.svelte';
  import { relogio } from '../relogio.svelte';
  import { tempoReal } from '../tempoReal.svelte';
  import type { ChamadaRede, Estacao, PreferenciasRedes, UltimosOuvidos } from '../tipos';

  let { estacao }: { estacao: Estacao | null } = $props();

  const fuso = $derived(estacao?.fuso_horario ?? 'America/Sao_Paulo');
  const msg = $derived(tempoReal.ultimo<UltimosOuvidos>('redes.brandmeister'));
  const lh = $derived(msg?.dados);
  const maximo = $derived(Math.max(1, ...(lh?.atividade ?? []).map((a) => a.segundos)));

  let editando = $state(false);
  let preferencias = $state<PreferenciasRedes | null>(null);
  let campoTgs = $state('');
  let campoIndicativos = $state('');
  let campoPrefixos = $state('');
  let erro = $state('');
  let salvando = $state(false);

  const hora = $derived(
    new Intl.DateTimeFormat('pt-BR', {
      timeZone: fuso,
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }),
  );

  onMount(() => {
    api
      .preferenciasRedes()
      .then((p) => (preferencias = p))
      .catch((e: Error) => (erro = e.message));
  });

  function abrirFiltro() {
    if (preferencias) {
      campoTgs = preferencias.talkgroups.join(', ');
      campoIndicativos = preferencias.indicativos.join(', ');
      campoPrefixos = preferencias.prefixos_id.join(', ');
    }
    erro = '';
    editando = true;
  }

  const lista = (texto: string) =>
    texto
      .split(/[\s,;]+/)
      .map((t) => t.trim())
      .filter(Boolean);

  async function salvarFiltro() {
    const tgs = lista(campoTgs).map(Number);
    if (tgs.some((n) => !Number.isInteger(n) || n <= 0)) {
      erro = 'Talkgroups: use só números, separados por vírgula.';
      return;
    }
    salvando = true;
    try {
      preferencias = await api.salvarPreferenciasRedes({
        talkgroups: tgs,
        indicativos: lista(campoIndicativos),
        prefixos_id: lista(campoPrefixos),
      });
      editando = false;
      erro = '';
    } catch (e) {
      erro = (e as Error).message;
    } finally {
      salvando = false;
    }
  }

  function decorrido(c: ChamadaRede): string {
    const s = Math.max(0, Math.round((relogio.agora.getTime() - Date.parse(c.inicio)) / 1000));
    return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')} s`;
  }

  const resumoFiltro = $derived(
    preferencias
      ? [
          preferencias.prefixos_id.length ? `IDs ${preferencias.prefixos_id.join(', ')}` : '',
          preferencias.talkgroups.length ? `TG ${preferencias.talkgroups.join(', ')}` : '',
          preferencias.indicativos.length
            ? `${preferencias.indicativos.length} indicativo(s)`
            : '',
        ]
          .filter(Boolean)
          .join(' · ')
      : '',
  );
</script>

<div class="redes-pagina">
  <div class="barra">
    <span class="rede" class:on={lh?.conectado} data-testid="redes-estado">
      <i></i>BrandMeister
      <small>{lh ? (lh.conectado ? 'ao vivo' : 'reconectando') : 'conectando'}</small>
    </span>
    <small class="filtro-atual" data-testid="redes-filtro">
      {resumoFiltro ? `Acompanhando: ${resumoFiltro}` : ''}
    </small>
    <Botao onclick={() => (editando ? (editando = false) : abrirFiltro())} aria-expanded={editando}>
      {editando ? 'Fechar filtro' : 'Filtro'}
    </Botao>
  </div>

  <section class="cartao ouvidos" aria-label="Últimos ouvidos">
    <header>
      <h2>Últimos ouvidos</h2>
      {#if lh}<small>{lh.recebidas.toLocaleString('pt-BR')} mensagens da rede</small>{/if}
    </header>
    {#if lh?.ouvidos.length}
      <div class="rolagem">
        <table>
          <thead>
            <tr>
              <th>Hora</th>
              <th>Indicativo</th>
              <th>Talkgroup</th>
              <th class="num">Duração</th>
              <th>Via</th>
            </tr>
          </thead>
          <tbody>
            {#each lh.ouvidos as c (c.sessao)}
              <tr data-testid="redes-ouvido">
                <td class="mono">{hora.format(new Date(c.inicio))}</td>
                <td>
                  <strong class="indicativo">{c.indicativo || c.dmr_id}</strong>
                  {#if c.nome}<small class="nome">{c.nome}</small>{/if}
                </td>
                <td>
                  {#if c.grupo}
                    <span class="tg mono">{c.talkgroup}</span>
                    <small>{c.nome_talkgroup}</small>
                  {:else}
                    <span class="privada">privada</span>
                  {/if}
                </td>
                <td class="num mono">{c.duracao_s ?? '—'} s</td>
                <td class="via">
                  <small>{c.via}</small>
                  {#if c.perda_pct}<small class="perda">{c.perda_pct}% perda</small>{/if}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {:else}
      <p class="nada" data-testid="redes-vazio">
        {lh
          ? 'Nenhuma chamada que combine com o filtro desde que a estação conectou.'
          : 'Conectando à BrandMeister…'}
      </p>
    {/if}
  </section>

  <div class="lado">
    {#if editando}
      <section class="cartao filtro" aria-label="Filtro dos últimos ouvidos">
        <h2>O que acompanhar</h2>
        <label>
          <span>Talkgroups</span>
          <input bind:value={campoTgs} inputmode="numeric" placeholder="724, 7242" />
        </label>
        <label>
          <span>Indicativos (em qualquer TG)</span>
          <input
            bind:value={campoIndicativos}
            autocapitalize="characters"
            placeholder="PY2TESTE, PU1ABC"
          />
        </label>
        <label>
          <span>Início do DMR ID (país)</span>
          <input bind:value={campoPrefixos} inputmode="numeric" placeholder="724 = Brasil" />
        </label>
        {#if erro}<p class="erro" role="alert">{erro}</p>{/if}
        <Botao variante="primario" onclick={salvarFiltro} disabled={salvando}>Salvar</Botao>
      </section>
    {:else}
      <section class="cartao no-ar" aria-label="No ar agora">
        <h2>No ar agora</h2>
        {#if lh?.no_ar.length}
          <ul>
            {#each lh.no_ar.slice(-3) as c (c.sessao)}
              <li data-testid="redes-no-ar">
                <span class="pulso"></span>
                <div>
                  <strong class="indicativo">{c.indicativo || c.dmr_id}</strong>
                  <small>
                    {c.grupo ? `TG ${c.talkgroup} ${c.nome_talkgroup}` : 'chamada privada'}
                  </small>
                </div>
                <span class="mono tempo">{decorrido(c)}</span>
              </li>
            {/each}
          </ul>
        {:else}
          <p class="nada">Ninguém no ar nos seus talkgroups agora.</p>
        {/if}
      </section>
      <section class="cartao atividade" aria-label="Talkgroups na última hora">
        <h2>Talkgroups · última hora</h2>
        {#if lh?.atividade.length}
          <ul>
            {#each lh.atividade.slice(0, 5) as a (a.talkgroup)}
              <li data-testid="redes-atividade">
                <span class="mono tg">{a.talkgroup}</span>
                <span class="barra-tg"><i style:width="{(a.segundos / maximo) * 100}%"></i></span>
                <small>{Math.round(a.segundos / 60)} min · {a.chamadas}</small>
                <small class="nome-tg">{a.nome}</small>
              </li>
            {/each}
          </ul>
        {:else}
          <p class="nada">Sem chamadas ainda.</p>
        {/if}
      </section>
    {/if}
  </div>

  <p class="credito" data-testid="redes-credito">
    {lh?.credito ?? 'Últimos ouvidos: rede BrandMeister (brandmeister.network)'} · só leitura,
    nada é transmitido
    {#if lh?.conectado_em}· conectado às {hora.format(new Date(lh.conectado_em))}{/if}
  </p>
</div>

<style>
  .redes-pagina {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: minmax(0, 1fr) 320px;
    grid-template-rows: auto minmax(0, 1fr) auto;
    gap: 8px var(--espaco);
    padding: 8px var(--espaco) 4px;
  }
  .barra {
    grid-column: 1 / -1;
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .rede {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-height: 44px;
    padding: 0 14px;
    border-radius: 999px;
    border: 1px solid var(--borda);
    font-weight: 700;
  }
  .rede i {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--ambar);
  }
  .rede.on i {
    background: var(--ok);
    box-shadow: 0 0 0 4px color-mix(in srgb, var(--ok) 25%, transparent);
  }
  .rede small {
    font-weight: 500;
  }
  .filtro-atual {
    margin-right: auto;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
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
    align-items: baseline;
    gap: 8px;
    margin-bottom: 4px;
  }
  h2 {
    margin: 0 auto 4px 0;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--texto-suave);
  }
  small {
    font-size: 12px;
    color: var(--texto-suave);
  }
  .rolagem {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
  }
  table {
    width: 100%;
    border-collapse: collapse;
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
    height: 44px;
    padding: 0 6px;
    border-top: 1px solid var(--borda);
    font-size: 15px;
    white-space: nowrap;
  }
  td small {
    margin-left: 6px;
  }
  .num {
    text-align: right;
  }
  .indicativo {
    font-weight: 700;
    letter-spacing: 0.02em;
  }
  .nome {
    display: inline-block;
    max-width: 120px;
    overflow: hidden;
    text-overflow: ellipsis;
    vertical-align: bottom;
  }
  .tg {
    color: var(--destaque);
    font-weight: 700;
  }
  .privada {
    font-size: 12px;
    color: var(--ambar);
  }
  .via small {
    margin: 0 6px 0 0;
  }
  .perda {
    color: var(--ambar);
  }
  .nada {
    margin: auto;
    max-width: 360px;
    text-align: center;
    color: var(--texto-suave);
  }
  .lado {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-height: 0;
  }
  .no-ar {
    flex: 0 0 auto;
    min-height: 150px;
  }
  .atividade {
    flex: 1;
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .no-ar li {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 6px 10px;
    border-radius: 10px;
    border: 1px solid color-mix(in srgb, var(--ok) 50%, var(--borda));
    background: color-mix(in srgb, var(--ok) 8%, transparent);
  }
  .no-ar li div {
    display: flex;
    flex-direction: column;
    flex: 1;
    min-width: 0;
  }
  .no-ar li small {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .pulso {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--ok);
    animation: pulso 1.2s ease-in-out infinite;
  }
  @keyframes pulso {
    50% {
      opacity: 0.3;
    }
  }
  .tempo {
    font-size: 14px;
  }
  .atividade li {
    display: grid;
    grid-template-columns: 64px 1fr auto;
    grid-template-rows: auto auto;
    align-items: center;
    column-gap: 8px;
  }
  .barra-tg {
    height: 8px;
    border-radius: 4px;
    background: var(--fundo);
    overflow: hidden;
  }
  .barra-tg i {
    display: block;
    height: 100%;
    background: var(--destaque);
  }
  .nome-tg {
    grid-column: 2 / -1;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .filtro {
    flex: 1;
    gap: 8px;
  }
  label {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  label span {
    font-size: 12px;
    color: var(--texto-suave);
  }
  input {
    min-height: var(--toque);
    padding: 0 12px;
    border: 1px solid var(--borda);
    border-radius: 10px;
    background: var(--fundo);
    color: var(--texto);
    font: inherit;
    font-size: 16px;
  }
  .erro {
    margin: 0;
    color: var(--perigo);
    font-size: 13px;
  }
  .credito {
    grid-column: 1 / -1;
    margin: 0;
    font-size: 12px;
    color: var(--texto-fraco);
  }
</style>
