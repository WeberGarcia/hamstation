<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Hotspot MMDVM (Fase 6). "Painel" (6a) mostra o que o MMDVMHost registrou.
  "Transmissão" (6b/6c) mostra se o TX está liberado, os serviços e, para o
  administrador, a configuração com as salvaguardas da seção 16. "Acesso"
  cuida do login e dos usuários; "Auditoria" lista tudo o que foi feito ou
  recusado. A parada rápida fica no topo enquanto o MMDVMHost roda.
-->
<script lang="ts" module>
  // A aba escolhida continua valendo ao sair e voltar para a página.
  let aba = $state<'painel' | 'transmissao' | 'acesso' | 'auditoria'>('painel');
</script>

<script lang="ts">
  import { onMount } from 'svelte';

  import { acesso } from '../acesso.svelte';
  import BotaoParar from '../components/BotaoParar.svelte';
  import { tempoReal } from '../tempoReal.svelte';
  import type { Estacao, ServicosHotspot } from '../tipos';
  import AcessoHotspot from './AcessoHotspot.svelte';
  import AuditoriaHotspot from './AuditoriaHotspot.svelte';
  import PainelMmdvm from './PainelMmdvm.svelte';
  import TransmissaoHotspot from './TransmissaoHotspot.svelte';

  let { estacao }: { estacao: Estacao | null } = $props();

  const servicos = $derived(tempoReal.ultimo<ServicosHotspot>('mmdvm.servicos')?.dados);

  onMount(() => {
    void acesso.carregar();
  });

  function ir(destino: typeof aba) {
    aba = destino;
  }
</script>

<main class="mmdvm">
  <div class="topo">
    <div class="abas" role="tablist" aria-label="Visão do hotspot">
      <button role="tab" aria-selected={aba === 'painel'} onclick={() => ir('painel')}>Painel</button>
      <button role="tab" aria-selected={aba === 'transmissao'} onclick={() => ir('transmissao')}>
        Transmissão
      </button>
      <button role="tab" aria-selected={aba === 'acesso'} onclick={() => ir('acesso')}>Acesso</button>
      <button role="tab" aria-selected={aba === 'auditoria'} onclick={() => ir('auditoria')}>
        Auditoria
      </button>
    </div>
    <span class="estado-tx" data-testid="hotspot-tx">
      {#if servicos?.tx}
        <span class="chip" class:liberado={servicos.tx.liberado}>
          TX {servicos.tx.liberado ? 'liberado' : 'bloqueado'}
        </span>
      {/if}
      <!-- Rodando, o botão vermelho de parar já diz isso; parado, o chip avisa. -->
      {#if servicos?.disponivel && !servicos.hotspot_rodando}
        <span class="chip">
          MMDVMHost parado
        </span>
      {/if}
    </span>
    {#if acesso.estado?.usuario}
      <button class="quem" onclick={() => ir('acesso')} title="Perfil {acesso.perfil}">
        {acesso.estado.usuario}
      </button>
    {/if}
    <BotaoParar />
  </div>

  {#if aba === 'transmissao'}
    <TransmissaoHotspot {estacao} irAcesso={() => ir('acesso')} />
  {:else if aba === 'acesso'}
    <AcessoHotspot />
  {:else if aba === 'auditoria'}
    <AuditoriaHotspot {estacao} irAcesso={() => ir('acesso')} />
  {:else}
    <PainelMmdvm {estacao} />
  {/if}
</main>

<style>
  .mmdvm {
    flex: 1;
    min-height: 0;
    display: flex;
    min-width: 0;
    flex-direction: column;
  }
  .topo {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
    padding: 8px var(--espaco) 0;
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
    min-width: 88px;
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
  .estado-tx {
    display: flex;
    gap: 6px;
    margin-left: auto;
  }
  .chip {
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid var(--borda);
    font-size: 12px;
    font-weight: 700;
    color: var(--texto-suave);
    white-space: nowrap;
  }
  .chip.liberado {
    color: var(--ambar);
    border-color: color-mix(in srgb, var(--ambar) 50%, transparent);
  }
  .quem {
    max-width: 140px;
    overflow: hidden;
    text-overflow: ellipsis;
    min-height: var(--toque);
    padding: 0 12px;
    border: 1px solid var(--borda);
    border-radius: 12px;
    background: none;
    color: var(--texto-suave);
    font: inherit;
    font-size: 13px;
    cursor: pointer;
    white-space: nowrap;
  }
</style>
