<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Quem me ouviu (Fase 4, entrega 4c): spots do indicativo da estação nas
  últimas 24 h, de skimmers (RBN) e de operadores, com sinal e distância.
  Ajuda a saber para onde o sinal está chegando agora.
-->
<script lang="ts">
  import { onMount } from 'svelte';

  import { api } from '../api';
  import { corFaixa, formatarKhz, mesmoIndicativo, NOME_CONTINENTE, resumirOuvidos } from '../dx';
  import { dx } from '../dx.svelte';
  import { distanciaKm, locatorParaCoordenadas } from '../geo';
  import type { SpotDx } from '../tipos';

  let { indicativo, grid }: { indicativo: string; grid: string | null } = $props();

  let lista = $state<SpotDx[]>([]);
  let carregado = $state(false);
  let erro = $state<string | null>(null);

  const resumo = $derived(resumirOuvidos(lista));
  const aqui = $derived(locatorParaCoordenadas(grid));
  const km = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });

  async function recarregar() {
    try {
      lista = await api.ouvido(24);
      erro = null;
    } catch (e) {
      erro = (e as Error).message;
    } finally {
      carregado = true;
    }
  }

  onMount(() => {
    recarregar();
  });

  // Um spot novo do seu indicativo chegou ao vivo: atualiza a lista.
  let ultimoVisto = '';
  $effect(() => {
    const s = dx.spots[0];
    if (!s || !indicativo || !mesmoIndicativo(s.indicativo, indicativo)) return;
    const chave = `${s.hora}|${s.spotter}`;
    if (chave === ultimoVisto) return;
    ultimoVisto = chave;
    recarregar();
  });

  function distancia(s: SpotDx): string {
    const la = locatorParaCoordenadas(s.locator_spotter);
    return aqui && la ? `${km.format(distanciaKm(aqui, la))} km` : '—';
  }

  const utc = (iso: string) => new Date(iso).toISOString().slice(11, 16);
</script>

<div class="ouvido">
  <section class="cartao resumo" aria-label="Resumo por banda">
    <header>
      <h2>Seu sinal nas últimas 24 h</h2>
      <span class="marca mono">{indicativo || '—'}</span>
    </header>
    {#if resumo.length}
      <ul>
        {#each resumo as r (r.faixa)}
          <li data-testid="ouvido-{r.faixa}">
            <span class="faixa" style:--cor={corFaixa(r.faixa)}>{r.faixa}</span>
            <span class="n"><strong class="mono">{r.ouvintes}</strong> ouvinte{r.ouvintes === 1 ? '' : 's'}</span>
            <span class="db mono">{r.melhorDb == null ? '—' : `${r.melhorDb > 0 ? '+' : ''}${r.melhorDb} dB`}</span>
          </li>
        {/each}
      </ul>
    {:else}
      <p class="vazio">
        {carregado
          ? 'Ninguém informou ter ouvido você nas últimas 24 h. Chame CQ em CW, RTTY ou FT8 e os skimmers do RBN mostram aqui onde o seu sinal chegou.'
          : 'Carregando…'}
      </p>
    {/if}
    <footer>Melhor relação sinal/ruído informada pelos skimmers em cada banda.</footer>
  </section>

  <section class="cartao lista" aria-label="Quem ouviu você">
    {#if erro}
      <p class="vazio">Não foi possível carregar: {erro}</p>
    {:else if lista.length}
      <div class="rolagem">
        <table>
          <thead>
            <tr>
              <th scope="col">UTC</th>
              <th scope="col">Ouvido por</th>
              <th scope="col">Onde</th>
              <th scope="col">Banda</th>
              <th scope="col" class="num">kHz</th>
              <th scope="col" class="num">Sinal</th>
              <th scope="col" class="num">WPM</th>
              <th scope="col" class="num">Distância</th>
            </tr>
          </thead>
          <tbody>
            {#each lista as s (`${s.hora}|${s.spotter}|${s.khz}`)}
              <tr data-testid="ouvinte">
                <td class="mono suave">{utc(s.hora)}</td>
                <td class="mono spotter">
                  {s.spotter}{#if s.skimmer}<span class="cont">RBN</span>{/if}
                </td>
                <td class="suave" title={s.continente_spotter ? NOME_CONTINENTE[s.continente_spotter] : ''}>
                  {s.continente_spotter ?? '—'}
                </td>
                <td><span class="faixa" style:--cor={corFaixa(s.faixa)}>{s.faixa ?? '—'}</span></td>
                <td class="mono num">{formatarKhz(s.khz)}</td>
                <td class="mono num">{s.snr_db == null ? '—' : `${s.snr_db} dB`}</td>
                <td class="mono num">{s.wpm ?? '—'}</td>
                <td class="mono num suave">{distancia(s)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {:else}
      <p class="vazio">{carregado ? 'Nenhum spot do seu indicativo ainda.' : 'Carregando…'}</p>
    {/if}
  </section>
</div>

<style>
  .ouvido {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 300px 1fr;
    gap: var(--espaco);
  }
  .cartao {
    display: flex;
    flex-direction: column;
    min-height: 0;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: linear-gradient(180deg, var(--fundo-cartao), var(--fundo-elevado));
  }
  .resumo {
    padding: 12px 14px 10px;
  }
  .lista {
    padding: 4px 6px 8px;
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
    font-size: 11px;
    color: var(--texto-suave);
  }
  ul {
    margin: 10px 0 0;
    padding: 0;
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 6px;
    overflow-y: auto;
  }
  li {
    display: grid;
    grid-template-columns: 56px 1fr auto;
    align-items: center;
    gap: 8px;
    padding: 4px 0;
    border-bottom: 1px solid color-mix(in srgb, var(--borda) 60%, transparent);
    color: var(--texto-suave);
    font-size: 13px;
  }
  li strong {
    font-size: 16px;
    color: var(--texto);
  }
  .db {
    font-size: 15px;
    font-weight: 700;
    color: var(--texto);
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
  .num {
    text-align: right;
  }
  .suave {
    color: var(--texto-suave);
  }
  .spotter {
    font-weight: 700;
  }
  .cont {
    display: inline-block;
    margin-left: 6px;
    padding: 0 4px;
    border-radius: 4px;
    border: 1px solid var(--destaque);
    font-size: 10px;
    font-weight: 400;
    color: var(--destaque);
    vertical-align: 1px;
  }
  .vazio {
    margin: auto;
    padding: 12px;
    font-size: 13px;
    color: var(--texto-fraco);
    text-align: center;
  }
  footer {
    margin-top: auto;
    padding-top: 6px;
    font-size: 11px;
    color: var(--texto-fraco);
  }
</style>
