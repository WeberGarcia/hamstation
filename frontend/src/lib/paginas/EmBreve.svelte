<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<script lang="ts">
  import Icone from '../components/Icone.svelte';
  import { navegacao } from '../navegacao.svelte';
  import type { Rota } from '../rotas';

  let { rota }: { rota: Rota } = $props();
</script>

<main class="em-breve">
  <div class="cartao">
    <span class="icone"><Icone nome={rota.icone} tamanho={48} /></span>
    <h1>{rota.titulo}</h1>
    <p class="descricao">{rota.descricao}</p>
    <p class="aviso">Este módulo ainda não está disponível.</p>
    <button onclick={() => navegacao.ir('painel')}>
      <Icone nome="voltar" tamanho={20} /> Voltar ao painel
    </button>
  </div>
</main>

<style>
  .em-breve {
    flex: 1;
    display: grid;
    place-items: center;
    padding: var(--espaco);
  }
  .cartao {
    max-width: 520px;
    text-align: center;
    padding: 32px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: var(--fundo-cartao);
  }
  .icone {
    color: var(--destaque);
  }
  h1 {
    margin: 12px 0 8px;
    font-size: 26px;
  }
  .descricao {
    color: var(--texto-suave);
    margin: 0 0 16px;
  }
  .aviso {
    color: var(--texto-fraco);
    font-size: 14px;
  }
  button {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-height: var(--toque);
    margin-top: 8px;
    padding: 0 20px;
    border-radius: 999px;
    border: 1px solid var(--borda);
    background: var(--fundo-elevado);
    color: var(--texto);
    font: inherit;
    cursor: pointer;
  }
</style>
