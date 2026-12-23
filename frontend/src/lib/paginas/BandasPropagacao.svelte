<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Bandas (Fase 3, entrega 3c): condição de HF por grupo de bandas e
  fenômenos de VHF, calculados por N0NBH (hamqsl.com), e a absorção da
  região D (DRAP do NOAA) no local da estação.
-->
<script lang="ts">
  import {
    ehDia,
    lerDrap,
    nomeFaixa,
    nomeVhf,
    rotuloCondicao,
    tomCondicao,
    traduzirMensagem,
  } from '../bandas';
  import { relogio } from '../relogio.svelte';
  import type { IndicadoresSolares } from '../tipos';

  let {
    ind,
    simulado,
    quando,
  }: { ind: IndicadoresSolares; simulado: boolean; quando: (iso: string | null | undefined) => string } =
    $props();

  const dia = $derived(ehDia(relogio.agora));
  const drap = $derived(ind.drap);
  const bandas = $derived(ind.bandas);
  const leituraDrap = $derived(lerDrap(drap?.local_mhz));
  const fmt = (v: number) => v.toLocaleString('pt-BR', { maximumFractionDigits: 1 });
</script>

<div class="bandas-pagina">
  <section class="cartao hf" aria-label="Bandas de HF">
    <header>
      <h2>Bandas de HF</h2>
      {#if simulado}<span class="marca simulado">SIMULADO</span>{/if}
      <span class="marca">PREVISÃO</span>
    </header>
    {#if bandas}
      <table>
        <thead>
          <tr>
            <th scope="col">Bandas</th>
            <th scope="col" class:agora={dia}>Dia{#if dia}<small>agora</small>{/if}</th>
            <th scope="col" class:agora={!dia}>Noite{#if !dia}<small>agora</small>{/if}</th>
          </tr>
        </thead>
        <tbody>
          {#each bandas.bandas as b (b.faixa)}
            <tr>
              <th scope="row" class="mono">{nomeFaixa(b.faixa)}</th>
              {#each [b.dia, b.noite] as c, i (i)}
                <td class:agora={i === 0 ? dia : !dia}>
                  <span class="chip {tomCondicao(c)}" data-testid="banda-{b.faixa}-{i === 0 ? 'dia' : 'noite'}">
                    {rotuloCondicao(c)}
                  </span>
                </td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
      <div class="extras">
        <span>Ruído esperado <strong class="mono">{bandas.ruido ?? '—'}</strong></span>
        <span>Campo geomagnético <strong>{bandas.campo_geomagnetico?.toLowerCase() ?? '—'}</strong></span>
      </div>
      <h3>VHF</h3>
      <ul class="vhf">
        {#each bandas.vhf as v (`${v.fenomeno}|${v.local}`)}
          <li class:aberta={v.aberta}>
            <span>{nomeVhf(v.fenomeno, v.local)}</span>
            <strong>{v.aberta ? v.estado : 'fechada'}</strong>
          </li>
        {/each}
      </ul>
      <footer>
        Cálculo de {bandas.fonte} · emitido {quando(bandas.medido_em)}
      </footer>
    {:else}
      <p class="vazio">Aguardando a condição das bandas do N0NBH (hamqsl.com).</p>
    {/if}
  </section>

  <section class="cartao drap {leituraDrap.tom}" aria-label="Absorção em HF">
    <header>
      <h2>Absorção em HF (DRAP)</h2>
      {#if simulado}<span class="marca simulado">SIMULADO</span>{/if}
    </header>
    {#if drap}
      <div class="valor mono" data-testid="drap-local">
        {drap.local_mhz == null ? '—' : fmt(drap.local_mhz)}<small>MHz</small>
      </div>
      <p class="leitura">{leituraDrap.texto}</p>
      {#if drap.local_mhz == null}
        <p class="dica">
          Informe o grid locator no cadastro da estação para ver a absorção no seu local.
        </p>
      {/if}
      <dl>
        <dt>Maior no mapa</dt>
        <dd class="mono">{fmt(drap.max_mhz)} MHz</dd>
        {#if drap.mensagem_raiosx}
          <dt>Raios X</dt>
          <dd>{traduzirMensagem(drap.mensagem_raiosx)}</dd>
        {/if}
        {#if drap.mensagem_protons}
          <dt>Prótons</dt>
          <dd>{traduzirMensagem(drap.mensagem_protons)}</dd>
        {/if}
        {#if drap.recuperacao && drap.recuperacao !== 'No Estimate'}
          <dt>Recuperação</dt>
          <dd>{drap.recuperacao}</dd>
        {/if}
      </dl>
      <p class="nota">
        Maior frequência com absorção de 1 dB ou mais na região D. Abaixo dela, sinais de HF
        enfraquecem ou somem.
      </p>
      <footer>{drap.fonte} · válido {quando(drap.medido_em)}</footer>
    {:else}
      <p class="vazio">Aguardando o DRAP do NOAA SWPC.</p>
    {/if}
  </section>
</div>

<style>
  .bandas-pagina {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 1.7fr 1fr;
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
  h2,
  h3 {
    margin: 0;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--texto-suave);
  }
  h2 {
    margin-right: auto;
  }
  h3 {
    margin-top: 10px;
  }
  table {
    width: 100%;
    margin-top: 8px;
    border-collapse: collapse;
  }
  th,
  td {
    padding: 5px 8px;
    text-align: left;
    border-bottom: 1px solid var(--borda);
  }
  thead th {
    font-size: 12px;
    font-weight: 600;
    color: var(--texto-suave);
  }
  thead small {
    margin-left: 6px;
    font-size: 10px;
    color: var(--destaque);
    text-transform: uppercase;
    letter-spacing: 0.06em;
  }
  tbody th {
    font-size: 16px;
    font-weight: 700;
  }
  .agora {
    background: color-mix(in srgb, var(--destaque) 8%, transparent);
  }
  .chip {
    display: inline-block;
    min-width: 92px;
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid var(--borda);
    font-weight: 700;
    text-align: center;
  }
  .chip.ok {
    border-color: var(--ok);
    color: var(--ok);
    background: color-mix(in srgb, var(--ok) 12%, transparent);
  }
  .chip.alerta {
    border-color: var(--alerta);
    color: var(--alerta);
    background: color-mix(in srgb, var(--alerta) 12%, transparent);
  }
  .chip.perigo {
    border-color: var(--perigo);
    color: var(--perigo);
    background: color-mix(in srgb, var(--perigo) 12%, transparent);
  }
  .extras {
    display: flex;
    gap: 20px;
    margin-top: 8px;
    font-size: 13px;
    color: var(--texto-suave);
  }
  .extras strong {
    color: var(--texto);
  }
  .vhf {
    margin: 4px 0 0;
    padding: 0;
    list-style: none;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 2px 16px;
    font-size: 13px;
  }
  .vhf li {
    display: flex;
    justify-content: space-between;
    gap: 8px;
    color: var(--texto-suave);
  }
  .vhf li strong {
    font-weight: 600;
    color: var(--texto-fraco);
  }
  .vhf li.aberta strong {
    color: var(--ok);
  }
  .valor {
    margin-top: 6px;
    font-size: 44px;
    font-weight: 700;
    line-height: 1.1;
  }
  .valor small {
    margin-left: 6px;
    font-size: 16px;
    color: var(--texto-suave);
  }
  .drap {
    border-top: 3px solid var(--borda);
  }
  .drap.ok {
    border-top-color: var(--ok);
  }
  .drap.ok .valor {
    color: var(--ok);
  }
  .drap.alerta {
    border-top-color: var(--alerta);
  }
  .drap.alerta .valor {
    color: var(--alerta);
  }
  .drap.perigo {
    border-top-color: var(--perigo);
  }
  .drap.perigo .valor {
    color: var(--perigo);
  }
  .leitura {
    margin: 4px 0 0;
    font-size: 15px;
  }
  .dica,
  .nota {
    margin: 6px 0 0;
    font-size: 12px;
    color: var(--texto-suave);
  }
  dl {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 4px 10px;
    margin: 10px 0 0;
    font-size: 13px;
  }
  dt {
    color: var(--texto-fraco);
  }
  dd {
    margin: 0;
  }
  footer {
    margin-top: auto;
    padding-top: 6px;
    font-size: 11px;
    color: var(--texto-fraco);
  }
  .vazio {
    margin: auto;
    color: var(--texto-fraco);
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
  .marca.simulado {
    border-color: var(--ambar);
    color: var(--ambar);
  }
</style>
