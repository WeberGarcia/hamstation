<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<script lang="ts">
  type Tom = 'ok' | 'alerta' | 'perigo' | 'neutro';
  let { rotulo, valor, tom = 'neutro' }: { rotulo: string; valor: string; tom?: Tom } = $props();
</script>

<div class="indicador {tom}" role="status" aria-label="{rotulo}: {valor}">
  <span class="ponto" aria-hidden="true"></span>
  <span class="rotulo">{rotulo}</span>
  <span class="valor">{valor}</span>
</div>

<style>
  .indicador {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    height: 32px;
    padding: 0 12px;
    border-radius: 999px;
    background: var(--fundo-cartao);
    border: 1px solid var(--borda);
    font-size: 13px;
    white-space: nowrap;
  }
  .rotulo {
    color: var(--texto-suave);
  }
  .valor {
    font-weight: 600;
  }
  .ponto {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--texto-fraco);
  }
  .ok .ponto {
    background: var(--ok);
    box-shadow: 0 0 8px var(--ok);
  }
  .alerta .ponto {
    background: var(--alerta);
  }
  .perigo {
    border-color: var(--perigo);
  }
  .perigo .ponto {
    background: var(--perigo);
  }
</style>
