<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Meteorologia (Fase 5, entrega 5a): tempo agora, próximas 24 horas e 7 dias
  no ponto da estação (centro do grid locator), do Open-Meteo. Cada número
  vem com a fonte e o horário; dado velho aparece marcado.
-->
<script lang="ts">
  import IconeTempo from '../components/IconeTempo.svelte';
  import {
    descricaoVento,
    desatualizado,
    direcaoVento,
    faixaSemana,
    hojeNoFuso,
    nomeDia,
    tipoTempo,
  } from '../clima';
  import { relogio } from '../relogio.svelte';
  import { tempoReal } from '../tempoReal.svelte';
  import type { AvisosInmet, Estacao, PrevisaoTempo } from '../tipos';

  let { estacao }: { estacao: Estacao | null } = $props();

  const fuso = $derived(estacao?.fuso_horario ?? 'America/Sao_Paulo');
  const msg = $derived(tempoReal.ultimo<PrevisaoTempo>('clima.previsao'));
  const p = $derived(msg?.dados);
  const simulado = $derived(msg?.natureza === 'simulado');
  const msgAvisos = $derived(tempoReal.ultimo<AvisosInmet>('clima.avisos'));
  const avisos = $derived(msgAvisos?.dados.avisos ?? []);
  const risco = $derived(p?.protecao);
  const NOME_RISCO = { normal: 'Sem risco previsto', atencao: 'Atenção', perigo: 'Perigo' };
  const dataHora = $derived(
    new Intl.DateTimeFormat('pt-BR', {
      timeZone: fuso,
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    }),
  );
  const velho = $derived(desatualizado(p?.atual.medido_em, relogio.agora));
  const hoje = $derived(hojeNoFuso(relogio.agora, fuso));
  const semana = $derived(p ? faixaSemana(p.dias) : null);
  // A cada 2 horas, para caber na tela de 7".
  const horas = $derived((p?.horas ?? []).filter((_, i) => i % 2 === 0).slice(0, 12));

  const um = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });
  const zero = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });
  const hora = $derived(
    new Intl.DateTimeFormat('pt-BR', { timeZone: fuso, hour: '2-digit', minute: '2-digit' }),
  );
  const soHora = $derived(new Intl.DateTimeFormat('pt-BR', { timeZone: fuso, hour: '2-digit' }));
  const graus = (v: number | null | undefined) => (v == null ? '—' : `${zero.format(v)}°`);
  const val = (v: number | null | undefined, f: Intl.NumberFormat, u: string) =>
    v == null ? '—' : `${f.format(v)} ${u}`;

  function posicao(v: number | null, faixa: { min: number; max: number } | null): number {
    if (v == null || !faixa || faixa.max === faixa.min) return 0;
    return ((v - faixa.min) / (faixa.max - faixa.min)) * 100;
  }
</script>

<div class="clima-pagina">
  {#if !estacao?.grid_locator}
    <section class="cartao vazio" data-testid="clima-sem-grid">
      <IconeTempo tipo="parcial" tamanho={56} />
      <h2>Tempo local</h2>
      <p>Informe o grid locator no cadastro da estação para ver o tempo e a previsão no seu local.</p>
    </section>
  {:else if !p}
    <section class="cartao vazio">
      <IconeTempo tipo="nublado" tamanho={56} />
      <h2>Tempo local</h2>
      <p>Aguardando os primeiros dados do Open-Meteo.</p>
    </section>
  {:else}
    {@const a = p.atual}
    <section class="cartao agora" aria-label="Tempo agora">
      <header>
        <h2>Agora em {estacao.cidade}</h2>
        {#if simulado}<span class="marca simulado">SIMULADO</span>{/if}
        {#if velho}<span class="marca velho" data-testid="clima-desatualizado">DESATUALIZADO</span>{/if}
      </header>
      <div class="principal">
        <IconeTempo tipo={tipoTempo(a.codigo)} dia={a.dia} tamanho={72} rotulo={a.descricao ?? ''} />
        <div>
          <strong class="temperatura mono" data-testid="clima-temperatura">{graus(a.temperatura)}</strong>
          <span class="descricao" data-testid="clima-descricao">{a.descricao ?? '—'}</span>
          <small>Sensação de {graus(a.sensacao)}</small>
        </div>
      </div>
      <dl class="detalhes">
        <div>
          <dt>Vento</dt>
          <dd data-testid="clima-vento">
            {val(a.vento_kmh, um, 'km/h')}
            {#if a.vento_kmh != null}<small>{direcaoVento(a.vento_direcao)} · {descricaoVento(a.vento_kmh)}</small>{/if}
          </dd>
        </div>
        <div><dt>Rajadas</dt><dd>{val(a.rajada_kmh, um, 'km/h')}</dd></div>
        <div><dt>Umidade</dt><dd>{val(a.umidade, zero, '%')}</dd></div>
        <div><dt>Pressão</dt><dd>{val(a.pressao_hpa, zero, 'hPa')}</dd></div>
        <div><dt>Nuvens</dt><dd>{val(a.nuvens, zero, '%')}</dd></div>
        <div><dt>Chuva agora</dt><dd>{val(a.chuva_mm, um, 'mm')}</dd></div>
      </dl>
      {#if risco}
        <div class="protecao {risco.nivel}" data-testid="clima-protecao" role="status">
          <strong>Proteção da estação · {NOME_RISCO[risco.nivel]}</strong>
          {#if risco.motivos.length}
            <span>{risco.motivos.join(' · ')}</span>
            {#if risco.raios}<span>Desconecte e aterre as antenas e não transmita.</span>{/if}
          {:else}
            <span>Sem trovoada nem rajadas fortes nas próximas 3 horas.</span>
          {/if}
          <small>Estimativa do modelo (Open-Meteo), não é detecção de raios.</small>
        </div>
      {/if}
      <div class="avisos" aria-label="Avisos do INMET">
        {#if !msgAvisos}
          <small class="sem-aviso">Avisos do INMET: aguardando a primeira consulta.</small>
        {:else if !avisos.length}
          <small class="sem-aviso" data-testid="inmet-nenhum">
            Nenhum aviso do INMET para a sua região.
          </small>
        {:else}
          {#each avisos as av (av.id)}
            <div class="aviso" style:--cor={av.cor} data-testid="inmet-aviso" title={av.riscos.join(' ')}>
              <strong>{av.evento} <span>{av.severidade}</span></strong>
              <small>
                {av.em_vigor ? 'Em vigor' : 'Previsto'}
                {#if av.inicio && !av.em_vigor}de {dataHora.format(new Date(av.inicio))}{/if}
                até {dataHora.format(new Date(av.fim))} · INMET
              </small>
            </div>
          {/each}
        {/if}
      </div>
      <footer>
        Medido às {a.medido_em ? hora.format(new Date(a.medido_em)) : '—'} · centro do grid
        {estacao.grid_locator}{#if msgAvisos}&nbsp;· avisos: INMET{/if}
      </footer>
    </section>

    <div class="coluna">
      <section class="cartao horas" aria-label="Próximas horas">
        <header><h2>Próximas 24 horas</h2></header>
        <ol>
          {#each horas as h (h.hora)}
            <li data-testid="clima-hora">
              <small>{soHora.format(new Date(h.hora))}h</small>
              <IconeTempo tipo={tipoTempo(h.codigo)} tamanho={26} />
              <strong class="mono">{graus(h.temperatura)}</strong>
              <span class="chuva" class:alta={(h.prob_chuva ?? 0) >= 60}>
                {h.prob_chuva == null ? '—' : `${h.prob_chuva}%`}
              </span>
            </li>
          {/each}
        </ol>
      </section>

      <section class="cartao dias" aria-label="Próximos 7 dias">
        <header><h2>7 dias</h2><small>chuva · rajadas</small></header>
        <ul>
          {#each p.dias as d (d.data)}
            <li data-testid="clima-dia">
              <span class="nome">{nomeDia(d.data, hoje)}</span>
              <IconeTempo tipo={tipoTempo(d.codigo)} tamanho={24} rotulo={d.descricao ?? ''} />
              <span class="min mono">{graus(d.minima)}</span>
              <span class="barra" aria-hidden="true">
                <i
                  style:left="{posicao(d.minima, semana)}%"
                  style:right="{100 - posicao(d.maxima, semana)}%"
                ></i>
              </span>
              <span class="max mono">{graus(d.maxima)}</span>
              <span class="chuva" class:alta={(d.prob_chuva ?? 0) >= 60}>
                {d.prob_chuva == null ? '—' : `${d.prob_chuva}%`}
                {#if d.chuva_mm}<small>{um.format(d.chuva_mm)} mm</small>{/if}
              </span>
              <span class="rajada mono">{val(d.rajada_max_kmh, zero, 'km/h')}</span>
            </li>
          {/each}
        </ul>
      </section>
    </div>
  {/if}
  <p class="credito" data-testid="clima-credito">
    {p?.credito ?? 'Dados do tempo: Open-Meteo.com (CC BY 4.0)'}
    {#if p}· obtido às {hora.format(new Date(p.obtido_em))}{/if}
    {#if msgAvisos}<span data-testid="inmet-credito">· {msgAvisos.dados.credito}</span>{/if}
  </p>
</div>

<style>
  .clima-pagina {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 400px minmax(0, 1fr);
    grid-template-rows: minmax(0, 1fr) auto;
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
  }
  h2 {
    margin: 0 auto 0 0;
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
  .marca {
    padding: 1px 6px;
    border-radius: 6px;
    border: 1px solid var(--borda);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
  }
  .marca.simulado,
  .marca.velho {
    border-color: var(--ambar);
    color: var(--ambar);
  }
  .principal {
    display: flex;
    align-items: center;
    gap: 16px;
    margin: 4px 0 6px;
  }
  .principal > div {
    display: flex;
    flex-direction: column;
    line-height: 1.15;
  }
  .temperatura {
    font-size: 48px;
    font-weight: 700;
  }
  .descricao {
    font-size: 18px;
    font-weight: 600;
  }
  .detalhes {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 6px;
    margin: 0;
  }
  .detalhes div {
    padding: 6px 10px;
    border-radius: 10px;
    border: 1px solid var(--borda);
  }
  dt {
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--texto-fraco);
  }
  dd {
    display: flex;
    flex-direction: column;
    margin: 0;
    font-size: 15px;
    font-weight: 600;
  }
  dd small {
    font-weight: 400;
  }
  .protecao {
    display: flex;
    flex-direction: column;
    gap: 1px;
    margin-top: 8px;
    padding: 6px 10px;
    border-radius: 10px;
    border: 1px solid var(--ok);
    background: color-mix(in srgb, var(--ok) 8%, transparent);
    font-size: 13px;
  }
  .protecao strong {
    color: var(--ok);
  }
  .protecao.atencao {
    border-color: var(--ambar);
    background: color-mix(in srgb, var(--ambar) 12%, transparent);
  }
  .protecao.atencao strong {
    color: var(--ambar);
  }
  .protecao.perigo {
    border-color: var(--perigo);
    background: color-mix(in srgb, var(--perigo) 16%, transparent);
  }
  .protecao.perigo strong {
    color: var(--perigo);
  }
  .protecao small {
    font-size: 11px;
    color: var(--texto-fraco);
  }
  .avisos {
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-height: 0;
    margin-top: 6px;
    overflow-y: auto;
  }
  .aviso {
    display: flex;
    flex-direction: column;
    padding: 4px 10px;
    border-left: 4px solid var(--cor);
    border-radius: 6px;
    background: color-mix(in srgb, var(--cor) 10%, transparent);
    font-size: 13px;
  }
  .aviso strong span {
    font-weight: 400;
    color: var(--texto-suave);
  }
  .sem-aviso {
    color: var(--texto-fraco);
  }
  footer {
    margin-top: auto;
    padding-top: 6px;
    font-size: 11px;
    color: var(--texto-fraco);
  }
  .coluna {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-height: 0;
  }
  .horas ol {
    display: grid;
    grid-template-columns: repeat(12, 1fr);
    margin: 6px 0 0;
    padding: 0;
    list-style: none;
  }
  .horas li {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    padding: 2px 0;
  }
  .horas li strong {
    font-size: 15px;
  }
  .chuva {
    font-size: 12px;
    color: var(--texto-suave);
  }
  .chuva.alta {
    color: #60a5fa;
    font-weight: 700;
  }
  .dias {
    flex: 1;
  }
  .dias ul {
    margin: 4px 0 0;
    padding: 0;
    list-style: none;
  }
  .dias li {
    display: grid;
    grid-template-columns: 70px 28px 36px 1fr 36px 92px 70px;
    align-items: center;
    gap: 8px;
    padding: 3px 4px;
    border-bottom: 1px solid color-mix(in srgb, var(--borda) 60%, transparent);
    font-size: 14px;
  }
  .dias .nome {
    font-weight: 600;
  }
  .min {
    color: var(--texto-suave);
    text-align: right;
  }
  .barra {
    position: relative;
    height: 6px;
    border-radius: 3px;
    background: color-mix(in srgb, var(--borda) 70%, transparent);
  }
  .barra i {
    position: absolute;
    top: 0;
    bottom: 0;
    border-radius: 3px;
    background: linear-gradient(90deg, #60a5fa, #ffb347);
  }
  .dias .chuva {
    display: flex;
    gap: 4px;
    align-items: baseline;
    font-size: 13px;
  }
  .rajada {
    font-size: 12px;
    color: var(--texto-suave);
    text-align: right;
  }
  .credito {
    grid-column: 1 / -1;
    margin: 0;
    font-size: 11px;
    color: var(--texto-fraco);
  }
</style>
