<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<script lang="ts">
  import { dataCurta, hora } from '../formato';
  import { relogio } from '../relogio.svelte';
  import { tempoReal } from '../tempoReal.svelte';
  import type { StatusSistema } from '../tipos';
  import { alertas } from '../alertas.svelte';
  import { navegacao } from '../navegacao.svelte';
  import Icone from './Icone.svelte';
  import Indicador from './Indicador.svelte';

  let { indicativo, fuso }: { indicativo: string; fuso: string } = $props();

  const status = $derived(tempoReal.ultimo<StatusSistema>('system.status')?.dados);
  const internet = $derived(
    status == null
      ? { valor: '…', tom: 'neutro' as const }
      : status.internet.online
        ? { valor: `${status.internet.latencia_ms} ms`, tom: 'ok' as const }
        : { valor: 'sem conexão', tom: 'perigo' as const },
  );
  const sistema = $derived(
    tempoReal.estado === 'ao_vivo'
      ? { valor: 'normal', tom: 'ok' as const }
      : { valor: 'sem contato', tom: 'alerta' as const },
  );
</script>

<header class="barra">
  <div class="marca">
    <button
      class="botao-menu"
      class:aberto={navegacao.menuAberto}
      aria-label={navegacao.menuAberto ? 'Fechar menu' : 'Abrir menu'}
      aria-expanded={navegacao.menuAberto}
      onclick={() => (navegacao.menuAberto = !navegacao.menuAberto)}
    >
      <Icone nome={navegacao.menuAberto ? 'fechar' : 'menu'} />
      {#if alertas.naoLidos && !navegacao.menuAberto}
        <span class="contador" title="Alertas não lidos">{alertas.naoLidos > 99 ? '99+' : alertas.naoLidos}</span>
      {/if}
    </button>
    <div>
      <div class="nome">HamStation <span>Hub</span></div>
      <div class="indicativo mono">{indicativo}</div>
    </div>
  </div>

  <div class="relogios">
    <div class="relogio">
      <span class="rotulo">UTC</span>
      <span class="mono hora" data-testid="hora-utc">{hora(relogio.agora)}</span>
      <span class="data">{dataCurta(relogio.agora)}</span>
    </div>
    <div class="relogio local">
      <span class="rotulo">Local</span>
      <span class="mono hora" data-testid="hora-local">{hora(relogio.agora, fuso)}</span>
      <span class="data">{dataCurta(relogio.agora, fuso)}</span>
    </div>
  </div>

  <div class="estados">
    <Indicador rotulo="Internet" valor={internet.valor} tom={internet.tom} />
    <Indicador rotulo="Sistema" valor={sistema.valor} tom={sistema.tom} />
  </div>
</header>

<style>
  .barra {
    display: grid;
    grid-template-columns: auto 1fr auto;
    align-items: center;
    gap: 12px;
    height: 64px;
    padding: 0 12px;
    background: var(--fundo-elevado);
    border-bottom: 1px solid var(--borda);
  }
  .marca {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .botao-menu {
    display: grid;
    place-items: center;
    width: var(--toque);
    height: var(--toque);
    border-radius: 12px;
    border: 1px solid var(--borda);
    background: var(--fundo-cartao);
    color: var(--texto);
    cursor: pointer;
  }
  .botao-menu {
    position: relative;
  }
  .contador {
    position: absolute;
    top: -6px;
    right: -6px;
    min-width: 20px;
    height: 20px;
    padding: 0 5px;
    border-radius: 999px;
    background: var(--alerta);
    color: #1a1204;
    font-size: 11px;
    font-weight: 800;
    line-height: 20px;
  }
  .botao-menu.aberto {
    border-color: var(--destaque);
    color: var(--destaque);
  }
  .nome {
    font-weight: 800;
    font-size: 16px;
    letter-spacing: 0.02em;
  }
  .nome span {
    font-weight: 400;
    color: var(--destaque);
  }
  .indicativo {
    font-size: 12px;
    color: var(--texto-suave);
  }
  .relogios {
    display: flex;
    justify-content: center;
    gap: 16px;
  }
  .relogio {
    display: grid;
    grid-template-columns: auto auto;
    column-gap: 8px;
    align-items: baseline;
  }
  .relogio .rotulo {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: var(--destaque);
  }
  .relogio.local .rotulo {
    color: var(--ambar);
  }
  .hora {
    font-size: 24px;
    font-weight: 600;
  }
  .data {
    grid-column: 2;
    font-size: 11px;
    color: var(--texto-suave);
  }
  .estados {
    display: flex;
    gap: 6px;
  }

  @media (max-width: 900px) {
    .barra {
      grid-template-columns: 1fr auto;
      height: auto;
      padding: 8px 12px;
    }
    .estados {
      grid-column: 1 / -1;
      flex-wrap: wrap;
    }
    .hora {
      font-size: 18px;
    }
  }
</style>
