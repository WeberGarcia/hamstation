<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<script lang="ts">
  import { percentual } from '../formato';

  let { rotulo, valor }: { rotulo: string; valor: number | null | undefined } = $props();
  const tom = $derived(valor == null ? '' : valor >= 90 ? 'perigo' : valor >= 70 ? 'alerta' : '');
</script>

<div class="medidor">
  <div class="linha">
    <span class="rotulo">{rotulo}</span>
    <span class="mono valor">{percentual(valor)}</span>
  </div>
  <div
    class="barra"
    role="meter"
    aria-label={rotulo}
    aria-valuemin="0"
    aria-valuemax="100"
    aria-valuenow={valor ?? 0}
  >
    <div class="preenchido {tom}" style:width="{Math.min(100, valor ?? 0)}%"></div>
  </div>
</div>

<style>
  .linha {
    display: flex;
    justify-content: space-between;
    font-size: 13px;
    margin-bottom: 6px;
  }
  .rotulo {
    color: var(--texto-suave);
  }
  .valor {
    font-weight: 600;
  }
  .barra {
    height: 8px;
    border-radius: 4px;
    background: var(--fundo);
    overflow: hidden;
  }
  .preenchido {
    height: 100%;
    border-radius: 4px;
    background: linear-gradient(90deg, var(--destaque), #5ee6d9);
    transition: width 0.6s ease;
  }
  .preenchido.alerta {
    background: var(--alerta);
  }
  .preenchido.perigo {
    background: var(--perigo);
  }
</style>
