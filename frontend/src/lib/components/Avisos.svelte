<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<script lang="ts">
  import { avisos } from '../avisos.svelte';
</script>

<div class="avisos" aria-live="polite">
  {#each avisos.lista as aviso (aviso.id)}
    <button class="aviso {aviso.tipo}" onclick={() => avisos.fechar(aviso.id)}>
      {aviso.texto}
    </button>
  {/each}
</div>

<style>
  .avisos {
    position: fixed;
    bottom: 44px;
    left: 50%;
    transform: translateX(-50%);
    z-index: 40;
    display: grid;
    gap: 8px;
  }
  .aviso {
    min-height: var(--toque);
    padding: 0 20px;
    border-radius: 12px;
    border: 1px solid var(--borda);
    border-left: 4px solid var(--destaque);
    background: var(--fundo-elevado);
    color: var(--texto);
    font: inherit;
    box-shadow: 0 8px 24px rgb(0 0 0 / 30%);
    cursor: pointer;
    animation: subir 0.2s ease-out;
  }
  .aviso.ok {
    border-left-color: var(--ok);
  }
  .aviso.atencao {
    border-left-color: var(--alerta);
  }
  .aviso.erro {
    border-left-color: var(--perigo);
  }
  @keyframes subir {
    from {
      opacity: 0;
      transform: translateY(8px);
    }
  }
</style>
