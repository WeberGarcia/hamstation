<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Interruptor liga/desliga com área de toque de 48 px. -->
<script lang="ts">
  let {
    ligado,
    rotulo,
    descricao = '',
    bloqueado = false,
    onmudar,
  }: {
    ligado: boolean;
    rotulo: string;
    descricao?: string;
    bloqueado?: boolean;
    onmudar: (valor: boolean) => void;
  } = $props();
</script>

<button
  class="chave"
  role="switch"
  aria-checked={ligado}
  aria-label={rotulo}
  disabled={bloqueado}
  onclick={() => onmudar(!ligado)}
>
  <span class="textos">
    <span class="rotulo">{rotulo}</span>
    {#if descricao}<small>{descricao}</small>{/if}
  </span>
  <span class="trilho" aria-hidden="true"><span class="bola"></span></span>
</button>

<style>
  .chave {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    width: 100%;
    min-height: var(--toque);
    padding: 6px 0;
    border: 0;
    background: none;
    color: var(--texto);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .chave:disabled {
    cursor: not-allowed;
  }
  .textos {
    display: grid;
  }
  small {
    font-size: 12px;
    color: var(--texto-fraco);
  }
  .trilho {
    flex-shrink: 0;
    position: relative;
    width: 46px;
    height: 26px;
    border-radius: 999px;
    background: var(--borda);
    transition: background 0.15s;
  }
  .bola {
    position: absolute;
    top: 3px;
    left: 3px;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    background: var(--fundo-elevado);
    box-shadow: 0 1px 3px rgb(0 0 0 / 30%);
    transition: transform 0.15s;
  }
  [aria-checked='true'] .trilho {
    background: var(--destaque);
  }
  [aria-checked='true'] .bola {
    transform: translateX(20px);
  }
  .chave:disabled .trilho {
    opacity: 0.6;
  }
</style>
