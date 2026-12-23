<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<script lang="ts">
  import { alertas } from '../alertas.svelte';
  import { navegacao } from '../navegacao.svelte';
  import { ROTAS_MENU } from '../rotas';
  import Icone from './Icone.svelte';

  function teclado(evento: KeyboardEvent) {
    if (evento.key === 'Escape') navegacao.menuAberto = false;
  }
</script>

<svelte:window onkeydown={teclado} />

<div class="fundo" role="dialog" aria-modal="true" aria-label="Menu principal">
  <nav>
    {#each ROTAS_MENU as rota (rota.id)}
      <button
        class="bloco"
        class:atual={navegacao.atual.id === rota.id}
        class:destaque={rota.id === 'painel'}
        aria-current={navegacao.atual.id === rota.id ? 'page' : undefined}
        onclick={() => navegacao.ir(rota.id)}
      >
        <span class="icone"><Icone nome={rota.icone} tamanho={28} /></span>
        <span class="titulo">
          {rota.titulo}
          {#if rota.id === 'painel'}<small>{rota.descricao}</small>{/if}
        </span>
        {#if rota.id === 'alertas' && alertas.naoLidos}
          <span class="nao-lidos">{alertas.naoLidos} não lido{alertas.naoLidos > 1 ? 's' : ''}</span>
        {/if}
        {#if rota.emBreve}
          <span class="em-breve">Em breve</span>
        {/if}
      </button>
    {/each}
  </nav>
</div>

<style>
  .fundo {
    position: absolute;
    inset: 0;
    z-index: 10;
    padding: var(--espaco);
    background: color-mix(in srgb, var(--fundo) 94%, transparent);
    backdrop-filter: blur(6px);
    animation: surgir 0.15s ease-out;
  }
  nav {
    height: 100%;
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    grid-template-rows: repeat(4, 1fr);
    gap: var(--espaco);
  }
  .bloco {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    justify-content: space-between;
    min-height: var(--toque);
    padding: 14px 16px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: var(--fundo-cartao);
    color: var(--texto);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .bloco:active {
    transform: scale(0.98);
  }
  .bloco.destaque {
    grid-column: span 2;
    grid-row: span 2;
    background: linear-gradient(135deg, color-mix(in srgb, var(--destaque) 18%, var(--fundo-cartao)), var(--fundo-cartao));
  }
  /* 10 blocos + o Painel (2x2) ocupam 14 das 16 células; os dois últimos
     (Alertas e Configurações) se estendem para fechar a grade sem buraco. */
  .bloco:nth-last-child(-n + 2) {
    grid-column: span 2;
  }
  .bloco.destaque .titulo {
    font-size: 22px;
  }
  .titulo small {
    display: block;
    margin-top: 4px;
    font-size: 14px;
    font-weight: 400;
    color: var(--texto-suave);
  }
  .bloco.atual {
    border-color: var(--destaque);
    box-shadow: inset 0 0 0 1px var(--destaque);
  }
  .icone {
    color: var(--destaque);
  }
  .titulo {
    font-size: 16px;
    font-weight: 600;
  }
  .nao-lidos {
    position: absolute;
    top: 10px;
    right: 10px;
    padding: 2px 8px;
    border-radius: 999px;
    background: var(--alerta);
    color: #1a1204;
    font-size: 11px;
    font-weight: 700;
  }
  .em-breve {
    position: absolute;
    top: 12px;
    right: 12px;
    font-size: 11px;
    color: var(--texto-fraco);
  }
  @keyframes surgir {
    from {
      opacity: 0;
      transform: scale(0.98);
    }
  }
</style>
