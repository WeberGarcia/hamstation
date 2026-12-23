<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Painel do hotspot MMDVM (Fase 6, entrega 6a): o que o MMDVMHost registrou, ao vivo.
  Os dois slots do DMR aparecem separados (o hotspot é duplex), com quem está
  no ar ou a última chamada de cada um; ao lado, as últimas transmissões com
  a qualidade (BER, perda de pacotes e RSSI) e o assistente de offset. Só
  leitura: nada aqui muda a configuração ou a transmissão do hotspot.
-->
<script lang="ts">
  import {
    CANAIS_DMR,
    OUTROS_MODOS,
    decorrido,
    deslocamento,
    destino,
    duracao,
    medidas,
    mhz,
    nomeCanal,
    origem,
    plural,
    resultado,
    ultimaDoCanal,
  } from '../mmdvm';
  import { relogio } from '../relogio.svelte';
  import { tempoReal } from '../tempoReal.svelte';
  import type { CanalMmdvm, Estacao, EstadoMmdvm, TransmissaoMmdvm } from '../tipos';

  let { estacao }: { estacao: Estacao | null } = $props();

  const fuso = $derived(estacao?.fuso_horario ?? 'America/Sao_Paulo');
  const estado = $derived(tempoReal.ultimo<EstadoMmdvm>('mmdvm.estado')?.dados);
  const config = $derived(estado?.config ?? null);
  const ultimas = $derived(estado?.ultimas ?? []);
  const semHost = $derived(estado?.leitura === 'sem_mmdvmhost');
  const offset = $derived(estado?.offset);

  const hora = $derived(
    new Intl.DateTimeFormat('pt-BR', {
      timeZone: fuso,
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }),
  );

  /** O modo que não é DMR mais recente: no ar agora ou a última chamada. */
  const outro = $derived.by(() => {
    const noAr = OUTROS_MODOS.map((c) => estado?.no_ar[c]).find(Boolean);
    return noAr ? { t: noAr, noAr: true } : cartao(ultimaDoCanal(ultimas, OUTROS_MODOS));
  });

  function cartao(t: TransmissaoMmdvm | undefined) {
    return t ? { t, noAr: false } : null;
  }

  function doCanal(canal: CanalMmdvm) {
    const noAr = estado?.no_ar[canal];
    return noAr ? { t: noAr, noAr: true } : cartao(ultimaDoCanal(ultimas, [canal]));
  }

  function curto(t: TransmissaoMmdvm): string {
    if (CANAIS_DMR.includes(t.canal)) return `TS${t.slot}`;
    return t.canal === 'YSF' ? 'C4FM' : t.canal;
  }

  const rotuloQualidade = { bom: 'boa', regular: 'regular', ruim: 'ruim' } as const;
</script>

{#snippet canal(titulo: string, info: { t: TransmissaoMmdvm; noAr: boolean } | null)}
  <section
    class="cartao canal"
    class:no-ar={info?.noAr}
    aria-label={titulo}
    data-testid="mmdvm-canal"
  >
    <header>
      <h2>{titulo}</h2>
      <span class="situacao">{info?.noAr ? 'no ar' : 'livre'}</span>
    </header>
    {#if info}
      {@const t = info.t}
      <div class="quem">
        {#if info.noAr}<span class="pulso" aria-hidden="true"></span>{/if}
        <strong class="indicativo">{t.de ?? '—'}</strong>
        <span class="destino mono">{destino(t)}</span>
      </div>
      <p class="detalhe">
        {#if info.noAr}
          <span>{origem(t, true)}</span>
          <span class="mono tempo">{decorrido(t.inicio, relogio.agora)}</span>
        {:else}
          <span>Última às {hora.format(new Date(t.inicio))}, {origem(t)}</span>
          <span class="mono">{duracao(t.duracao_s)}</span>
          {#if t.qualidade}<span class="nota {t.qualidade}">{rotuloQualidade[t.qualidade]}</span>{/if}
        {/if}
      </p>
      {#if t.via}<small>via {t.via}</small>{/if}
    {:else}
      <p class="nada">Nenhuma chamada registrada ainda.</p>
    {/if}
  </section>
{/snippet}

<div class="mmdvm-pagina">
  <div class="barra">
    <span class="leitura {estado?.leitura ?? 'iniciando'}" data-testid="mmdvm-leitura">
      <i></i>{estado?.leitura_texto ?? 'Conectando…'}
    </span>
    {#if config}
      <span class="frequencias" data-testid="mmdvm-frequencias">
        <span>RX <strong class="mono">{mhz(config.rx_hz)}</strong></span>
        <span>TX <strong class="mono">{mhz(config.tx_hz)}</strong></span>
        <small>MHz</small>
        {#if config.duplex}
          <span class="selo">Duplex {deslocamento(config.rx_hz, config.tx_hz) ?? ''}</span>
        {:else if config.duplex === false}
          <span class="selo">Simplex</span>
        {/if}
      </span>
      <span class="modos">
        {#each config.modos as m (m)}<span class="modo">{m === 'YSF' ? 'C4FM' : m}</span>{/each}
      </span>
    {/if}
  </div>

  {#if semHost}
    <section class="cartao explicacao" data-testid="mmdvm-sem-host">
      <h2>Hotspot não encontrado</h2>
      <p>
        Este computador não tem o MMDVMHost. No Raspberry Pi com Pi-Star ou WPSD, o painel encontra
        sozinho a configuração (<code>/etc/mmdvmhost</code>) e o log (<code>/var/log/pi-star</code>).
        Em outro lugar, informe a pasta do log em <code>HAMSTATION_MMDVM_LOG_DIR</code> no arquivo
        <code>.env</code>.
      </p>
      <p>Nada é inventado: sem o log, o painel fica vazio.</p>
    </section>
  {:else}
    <div class="canais">
      {@render canal('Slot 1 · DMR', doCanal('DMR1'))}
      {@render canal('Slot 2 · DMR', doCanal('DMR2'))}
      {#if outro}
        {@render canal(nomeCanal(outro.t.canal), outro)}
      {/if}
    </div>

    <section class="cartao ultimas" aria-label="Últimas transmissões">
      <header>
        <h2>Últimas transmissões</h2>
        {#if estado?.dia}
          <small data-testid="mmdvm-dia">
            Hoje: {plural(estado.dia.transmissoes, 'chamada')} ·
            {estado.dia.minutos.toLocaleString('pt-BR')} min ·
            {plural(estado.dia.indicativos, 'indicativo')}
            {#if estado.dia.ber_medio_rf !== null}
              · BER médio RF {estado.dia.ber_medio_rf.toLocaleString('pt-BR')} %
            {/if}
          </small>
        {/if}
      </header>
      {#if ultimas.length}
        <div class="rolagem">
          <table>
            <thead>
              <tr>
                <th>Hora</th>
                <th>Canal</th>
                <th>Indicativo</th>
                <th>Destino</th>
                <th class="num">Duração</th>
                <th>Qualidade</th>
              </tr>
            </thead>
            <tbody>
              {#each ultimas as t (t.id)}
                <tr data-testid="mmdvm-ultima" class:recusada={t.resultado === 'rejeitado'}>
                  <td class="mono">{hora.format(new Date(t.inicio))}</td>
                  <td>
                    <span class="canal-curto">{curto(t)}</span>
                    <small class="orig {t.origem}">{t.origem === 'rf' ? 'RF' : 'rede'}</small>
                  </td>
                  <td><strong class="indicativo">{t.de ?? '—'}</strong></td>
                  <td class="mono">{destino(t)}</td>
                  <td class="num mono">{duracao(t.duracao_s)}</td>
                  <td class="qual">
                    {#if t.qualidade}
                      <span class="nota {t.qualidade}">{rotuloQualidade[t.qualidade]}</span>
                    {/if}
                    <small>{t.resultado === 'ok' ? medidas(t, false) : resultado(t)}</small>
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {:else}
        <p class="nada" data-testid="mmdvm-vazio">
          {estado?.leitura === 'sem_log'
            ? 'O MMDVMHost ainda não registrou nada hoje.'
            : 'Nenhuma transmissão registrada ainda.'}
        </p>
      {/if}
      {#if offset}
        <p class="offset {offset.situacao}" data-testid="mmdvm-offset">
          <strong>Assistente de offset</strong>
          {offset.texto}
        </p>
      {/if}
    </section>
  {/if}

  <p class="credito" data-testid="mmdvm-credito">
    {#if estado?.fonte === 'demonstração'}
      Hotspot simulado: indicativos fictícios, nada disso aconteceu no ar.
    {:else if estado?.leitura === 'lendo'}
      Lido do log do MMDVMHost{estado.arquivo_log ? ` (${estado.arquivo_log})` : ''}.
    {/if}
    Este painel só lê: nada é alterado no hotspot.
    {#if estado?.firmware}<span data-testid="mmdvm-firmware">Placa: {estado.firmware}</span>{/if}
  </p>
</div>

<style>
  .mmdvm-pagina {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 330px minmax(0, 1fr);
    grid-template-rows: auto minmax(0, 1fr) auto;
    gap: 8px var(--espaco);
    padding: 8px var(--espaco) 4px;
  }
  .offset {
    margin: 6px 0 0;
    padding: 6px 10px;
    border-radius: 10px;
    font-size: 12px;
    line-height: 1.35;
    color: var(--texto-suave);
    background: var(--fundo-elevado);
  }
  .offset strong {
    margin-right: 6px;
    color: var(--texto);
  }
  .offset.ajustar {
    color: var(--ambar);
    background: color-mix(in srgb, var(--ambar) 12%, transparent);
  }
  .barra {
    grid-column: 1 / -1;
    display: flex;
    align-items: center;
    gap: 14px;
    min-width: 0;
  }
  .leitura {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-height: 44px;
    padding: 0 14px;
    border-radius: 999px;
    border: 1px solid var(--borda);
    font-weight: 700;
    white-space: nowrap;
  }
  .leitura i {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--ambar);
  }
  .leitura.lendo i,
  .leitura.demonstracao i {
    background: var(--ok);
    box-shadow: 0 0 0 4px color-mix(in srgb, var(--ok) 25%, transparent);
  }
  .leitura.sem_mmdvmhost i {
    background: var(--texto-fraco);
  }
  .frequencias {
    display: inline-flex;
    align-items: baseline;
    gap: 10px;
    white-space: nowrap;
    color: var(--texto-suave);
  }
  .frequencias strong {
    font-size: 18px;
    color: var(--texto);
  }
  .selo,
  .modo {
    padding: 3px 8px;
    border-radius: 6px;
    border: 1px solid var(--borda);
    font-size: 12px;
    font-weight: 600;
    color: var(--texto-suave);
  }
  .selo {
    color: var(--destaque);
    border-color: color-mix(in srgb, var(--destaque) 40%, transparent);
  }
  .modos {
    display: flex;
    gap: 6px;
    margin-left: auto;
  }
  .cartao {
    display: flex;
    flex-direction: column;
    min-height: 0;
    padding: 10px 14px;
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
  .canais {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-height: 0;
  }
  .canal {
    flex: 1;
    justify-content: center;
    gap: 2px;
  }
  .canal.no-ar {
    border-color: color-mix(in srgb, var(--ok) 55%, var(--borda));
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--ok) 12%, var(--fundo-cartao)),
      var(--fundo-elevado)
    );
  }
  .situacao {
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--texto-fraco);
  }
  .no-ar .situacao {
    color: var(--ok);
  }
  .quem {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
  }
  .quem .indicativo {
    font-size: 26px;
    line-height: 1.1;
  }
  .destino {
    font-size: 16px;
    font-weight: 700;
    color: var(--destaque);
    white-space: nowrap;
  }
  .detalhe {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 10px;
    margin: 0;
    font-size: 13px;
    color: var(--texto-suave);
  }
  .tempo {
    font-size: 18px;
    font-weight: 700;
    color: var(--ok);
  }
  .pulso {
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: var(--ok);
    animation: pulso 1.2s ease-in-out infinite;
  }
  @keyframes pulso {
    50% {
      opacity: 0.3;
    }
  }
  .indicativo {
    font-weight: 700;
    letter-spacing: 0.02em;
  }
  .nota {
    padding: 1px 7px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }
  .nota.bom {
    color: var(--ok);
    background: color-mix(in srgb, var(--ok) 16%, transparent);
  }
  .nota.regular {
    color: var(--ambar);
    background: color-mix(in srgb, var(--ambar) 16%, transparent);
  }
  .nota.ruim {
    color: var(--perigo);
    background: color-mix(in srgb, var(--perigo) 16%, transparent);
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
  .num {
    text-align: right;
  }
  .canal-curto {
    font-weight: 700;
  }
  .orig {
    margin-left: 4px;
  }
  .orig.rf {
    color: var(--destaque);
  }
  .qual small {
    margin-left: 6px;
  }
  .recusada td {
    color: var(--texto-fraco);
  }
  .nada {
    margin: auto;
    max-width: 360px;
    text-align: center;
    color: var(--texto-suave);
  }
  .explicacao {
    grid-column: 1 / -1;
    justify-content: center;
    max-width: 640px;
    justify-self: center;
    font-size: 15px;
    line-height: 1.5;
  }
  .explicacao p {
    margin: 6px 0;
  }
  code {
    font-size: 13px;
  }
  .credito {
    grid-column: 1 / -1;
    margin: 0;
    font-size: 11px;
    color: var(--texto-fraco);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .credito span {
    margin-left: 6px;
  }
</style>
