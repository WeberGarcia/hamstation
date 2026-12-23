<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<script lang="ts">
  import { ICONES, type NomeIcone } from './icones';

  let { nome, tamanho = 24 }: { nome: NomeIcone; tamanho?: number } = $props();
</script>

<svg
  width={tamanho}
  height={tamanho}
  viewBox="0 0 24 24"
  fill="none"
  stroke="currentColor"
  stroke-width="2"
  stroke-linecap="round"
  stroke-linejoin="round"
  aria-hidden="true"
>
  <path d={ICONES[nome]} />
</svg>
