<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Desenhos próprios do tempo (grade de 24×24, traço de 2 px), por tipo e dia/noite. -->
<script lang="ts">
  import type { TipoTempo } from '../clima';

  let {
    tipo,
    dia = true,
    tamanho = 32,
    rotulo = '',
  }: { tipo: TipoTempo; dia?: boolean; tamanho?: number; rotulo?: string } = $props();

  const NUVEM = 'M7 17h10a3.5 3.5 0 0 0 0-7a5 5 0 0 0-9.6 1.6A2.7 2.7 0 0 0 7 17z';
  const NUVEM_PEQ = 'M9 18h8a3 3 0 0 0 0-6a4.3 4.3 0 0 0-8.2 1.4A2.3 2.3 0 0 0 9 18z';
  const SOL = 'M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8M12 2.5v2M12 19.5v2M4.6 4.6l1.4 1.4M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4L6 18M18 6l1.4-1.4';
  const SOL_ATRAS = 'M9 5a4 4 0 0 0-3.9 5M9 1.5v1.5M3.4 3.4l1 1M1.5 9H3M14.6 3.4l-1 1';
  const LUA = 'M18 14.5A7 7 0 0 1 9.5 6a7 7 0 1 0 8.5 8.5z';
  const LUA_ATRAS = 'M10 3.5A4.5 4.5 0 0 0 4 9.6';
</script>

<svg
  viewBox="0 0 24 24"
  width={tamanho}
  height={tamanho}
  role={rotulo ? 'img' : undefined}
  aria-label={rotulo || undefined}
  aria-hidden={rotulo ? undefined : 'true'}
  class="tempo"
>
  {#if tipo === 'limpo'}
    <path d={dia ? SOL : LUA} class={dia ? 'sol' : 'lua'} />
  {:else if tipo === 'parcial'}
    <path d={dia ? SOL_ATRAS : LUA_ATRAS} class={dia ? 'sol' : 'lua'} />
    <path d={NUVEM_PEQ} class="nuvem" />
  {:else if tipo === 'nevoeiro'}
    <path d="M4 9h16M6 13h12M4 17h16" class="nuvem" />
  {:else}
    <path d={NUVEM} transform="translate(0 -3)" class="nuvem" />
    {#if tipo === 'chuva'}
      <path d="M8 17l-1 3M12 17l-1 3M16 17l-1 3" class="agua" />
    {:else if tipo === 'garoa'}
      <path d="M8 18v.5M12 19v.5M16 18v.5" class="agua" />
    {:else if tipo === 'trovoada'}
      <path d="M13 14l-3 4h3l-2 4" class="raio" />
    {:else if tipo === 'neve'}
      <path d="M8 17v3M6.7 18.5h2.6M16 17v3M14.7 18.5h2.6" class="neve" />
    {/if}
  {/if}
</svg>

<style>
  .tempo {
    flex: none;
  }
  path {
    fill: none;
    stroke-width: 1.8;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .sol {
    stroke: #ffd54a;
  }
  .lua {
    stroke: #c7d2fe;
  }
  .nuvem {
    stroke: var(--texto-suave);
  }
  .agua {
    stroke: #60a5fa;
  }
  .raio {
    stroke: var(--ambar);
  }
  .neve {
    stroke: #e0f2fe;
  }
</style>
