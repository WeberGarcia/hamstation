<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Parada rápida do hotspot (seção 16.1). Um toque só, sem diálogo: parar só
  reduz o risco. Aparece enquanto o MMDVMHost estiver rodando. Na tela da
  estação funciona sem login; de outro computador da rede, precisa entrar.
-->
<script lang="ts">
  import { acesso } from '../acesso.svelte';
  import { api } from '../api';
  import { avisos } from '../avisos.svelte';
  import { tempoReal } from '../tempoReal.svelte';
  import type { ServicosHotspot } from '../tipos';

  let { compacto = false }: { compacto?: boolean } = $props();

  const servicos = $derived(tempoReal.ultimo<ServicosHotspot>('mmdvm.servicos')?.dados);
  let parando = $state(false);
  let parado = $state(false);

  // Quando o estado novo chega pelo barramento, o botão volta a valer.
  $effect(() => {
    if (!servicos?.hotspot_rodando) parado = false;
  });

  async function parar() {
    parando = true;
    try {
      await api.pararHotspot();
      parado = true;
      avisos.mostrar('Hotspot parado: o MMDVMHost não transmite mais.', 'ok', 5000);
    } catch (e) {
      const motivo = (e as Error).message;
      avisos.mostrar(`Não parou: ${motivo}`, 'erro', 8000);
      void acesso.carregar();
    } finally {
      parando = false;
    }
  }
</script>

{#if servicos?.hotspot_rodando && !parado}
  <button
    class="parar"
    class:compacto
    onclick={parar}
    disabled={parando}
    data-testid="parar-hotspot"
    aria-label="Parar o hotspot agora"
  >
    <span class="quadrado" aria-hidden="true"></span>
    {parando ? 'Parando…' : compacto ? 'Parar hotspot' : 'PARAR HOTSPOT'}
  </button>
{/if}

<style>
  .parar {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    min-height: var(--toque);
    padding: 0 18px;
    border: 0;
    border-radius: 12px;
    background: var(--perigo);
    color: #fff;
    font: inherit;
    font-weight: 800;
    letter-spacing: 0.04em;
    white-space: nowrap;
    cursor: pointer;
  }
  .parar.compacto {
    padding: 0 14px;
    font-weight: 700;
    letter-spacing: 0;
  }
  .parar:active:not(:disabled) {
    transform: scale(0.97);
  }
  .parar:disabled {
    opacity: 0.7;
  }
  .quadrado {
    width: 14px;
    height: 14px;
    border-radius: 2px;
    background: currentColor;
  }
</style>
