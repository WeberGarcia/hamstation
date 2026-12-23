<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Descanso de tela. Cobre tudo, então o toque que acorda a tela nunca chega
  aos botões de baixo (acorda no clique completo, não no primeiro contato).
  O conteúdo muda um pouco de lugar a cada minuto para poupar a tela.
-->
<script lang="ts">
  import { alertas } from '../alertas.svelte';
  import { descanso } from '../descanso.svelte';
  import { dataCurta, hora } from '../formato';
  import { relogio } from '../relogio.svelte';
  import { tempoReal } from '../tempoReal.svelte';
  import type { StatusSistema } from '../tipos';

  let { indicativo, fuso }: { indicativo: string; fuso: string } = $props();

  const status = $derived(tempoReal.ultimo<StatusSistema>('system.status')?.dados);
  const minuto = $derived(Math.floor(relogio.agora.getTime() / 60000));
  const deslocamento = $derived({ x: ((minuto * 37) % 61) - 30, y: ((minuto * 23) % 41) - 20 });
  const horaLocal = $derived(hora(relogio.agora, fuso).slice(0, 5));
  const horaUtc = $derived(hora(relogio.agora).slice(0, 5));

  function teclado(evento: KeyboardEvent) {
    evento.preventDefault();
    descanso.acordar();
  }
</script>

<svelte:window onkeydown={teclado} />

<button class="descanso" aria-label="Descanso de tela. Toque para voltar" onclick={() => descanso.acordar()}>
  <div class="conteudo" style="transform: translate({deslocamento.x}px, {deslocamento.y}px)">
    <div class="indicativo mono">{indicativo}</div>
    <div class="hora mono" data-testid="descanso-hora">{horaLocal}</div>
    <div class="data">{dataCurta(relogio.agora, fuso)} · <span class="mono">{horaUtc} UTC</span></div>
    <div class="indices">
      <span>
        Internet
        <strong class:ruim={status && !status.internet.online}>
          {status == null ? '…' : status.internet.online ? `${status.internet.latencia_ms} ms` : 'sem conexão'}
        </strong>
      </span>
      {#if status?.temperatura_cpu != null}
        <span>CPU <strong>{Math.round(status.temperatura_cpu)} °C</strong></span>
      {/if}
      <span>
        Alertas <strong class:atencao={alertas.naoLidos > 0}>
          {alertas.naoLidos ? `${alertas.naoLidos} não lido${alertas.naoLidos > 1 ? 's' : ''}` : 'nenhum'}
        </strong>
      </span>
    </div>
    <div class="dica">Toque para voltar</div>
  </div>
</button>

<style>
  .descanso {
    position: fixed;
    inset: 0;
    z-index: 100;
    display: grid;
    place-items: center;
    width: 100%;
    border: 0;
    background: #000;
    color: #8a96a6;
    font: inherit;
    cursor: none;
    animation: entrar 1.2s ease-out;
  }
  .conteudo {
    display: grid;
    justify-items: center;
    gap: 6px;
    transition: transform 2s ease;
  }
  .indicativo {
    font-size: 20px;
    letter-spacing: 0.2em;
    color: #4f8f8a;
  }
  .hora {
    font-size: 150px;
    font-weight: 300;
    line-height: 1;
    color: #a8b4c4;
  }
  .data {
    font-size: 20px;
  }
  .indices {
    display: flex;
    gap: 28px;
    margin-top: 18px;
    font-size: 16px;
  }
  strong {
    color: #a8b4c4;
    font-weight: 600;
  }
  .ruim {
    color: #b85c5c;
  }
  .atencao {
    color: #b88a4a;
  }
  .dica {
    margin-top: 22px;
    font-size: 13px;
    color: #4a5462;
  }
  @keyframes entrar {
    from {
      opacity: 0;
    }
  }
</style>
