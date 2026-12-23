<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Campos do cadastro da estação (R13, R5): usados pelo assistente de primeira
  configuração, uma parte por etapa, e pela edição em Configurações.
  A busca de cidade preenche localidade, fuso e grid locator; o grid também
  pode ser digitado (sem internet ou para mais precisão).
-->
<script lang="ts">
  import { api } from '../api';
  import { aplicarCidade, FUSOS, type Erros, type FormEstacao } from '../cadastro';
  import type { Cidade } from '../tipos';
  import Botao from './Botao.svelte';

  type Secao = 'estacao' | 'local' | 'hotspot';

  let {
    form = $bindable(),
    erros = {},
    secoes = ['estacao', 'local', 'hotspot'],
  }: { form: FormEstacao; erros?: Erros; secoes?: Secao[] } = $props();

  let busca = $state('');
  let resultados = $state<Cidade[] | null>(null);
  let buscando = $state(false);
  let erroBusca = $state('');

  const fusos = $derived(
    FUSOS.some((f) => f.id === form.fuso) ? FUSOS : [...FUSOS, { id: form.fuso, nome: form.fuso }],
  );

  async function buscar() {
    if (busca.trim().length < 2) return;
    buscando = true;
    erroBusca = '';
    try {
      resultados = await api.buscarCidades(busca.trim());
      if (!resultados.length) erroBusca = 'Nenhuma cidade encontrada. Confira o nome.';
    } catch (e) {
      resultados = null;
      erroBusca = (e as Error).message;
    } finally {
      buscando = false;
    }
  }

  function escolher(c: Cidade) {
    form = aplicarCidade(form, c);
    resultados = null;
    busca = '';
  }
</script>

<div class="campos-estacao">
  {#if secoes.includes('estacao')}
    <div class="linha">
      <label class="largo">
        Nome do operador
        <input
          bind:value={form.operador}
          maxlength="60"
          autocomplete="name"
          data-testid="cad-operador"
        />
        {#if erros.operador}<small class="erro">{erros.operador}</small>{/if}
      </label>
      <label>
        Indicativo
        <input
          bind:value={form.indicativo}
          maxlength="10"
          class="mono"
          autocomplete="off"
          autocapitalize="characters"
          data-testid="cad-indicativo"
        />
        {#if erros.indicativo}<small class="erro">{erros.indicativo}</small>{/if}
      </label>
      <div class="campo">
        <span>Classe</span>
        <div class="opcoes" role="radiogroup" aria-label="Classe da licença">
          {#each ['A', 'B', 'C'] as const as c (c)}
            <button
              type="button"
              role="radio"
              aria-checked={form.classe === c}
              onclick={() => (form.classe = form.classe === c ? '' : c)}
              data-testid="cad-classe-{c}">{c}</button
            >
          {/each}
        </div>
      </div>
    </div>
  {/if}

  {#if secoes.includes('local')}
    <div class="linha busca">
      <label class="largo">
        Buscar a cidade
        <input
          bind:value={busca}
          placeholder="Ex.: Guarapari"
          maxlength="80"
          onkeydown={(e) => e.key === 'Enter' && buscar()}
          data-testid="cad-busca"
        />
      </label>
      <Botao disabled={buscando || busca.trim().length < 2} onclick={buscar} data-testid="cad-buscar">
        {buscando ? 'Buscando…' : 'Buscar'}
      </Botao>
    </div>
    {#if erroBusca}<small class="erro">{erroBusca}</small>{/if}
    {#if resultados?.length}
      <ul class="resultados" data-testid="cad-resultados">
        {#each resultados as c (`${c.latitude},${c.longitude}`)}
          <li>
            <button type="button" onclick={() => escolher(c)}>
              <strong>{c.nome}</strong>
              <span>{[c.estado, c.pais].filter(Boolean).join(', ')}</span>
              <span class="mono">{c.grid_locator}</span>
            </button>
          </li>
        {/each}
      </ul>
    {/if}
    <div class="linha">
      <label class="largo">
        Cidade
        <input bind:value={form.cidade} maxlength="80" data-testid="cad-cidade" />
        {#if erros.cidade}<small class="erro">{erros.cidade}</small>{/if}
      </label>
      <label>
        Estado
        <input bind:value={form.estado} maxlength="80" data-testid="cad-estado" />
      </label>
    </div>
    <div class="linha">
      <label>
        Grid locator
        <input
          bind:value={form.grid}
          maxlength="6"
          class="mono"
          placeholder="GG87jc"
          autocomplete="off"
          data-testid="cad-grid"
        />
        {#if erros.grid}<small class="erro">{erros.grid}</small>{/if}
      </label>
      <label class="largo">
        Fuso horário
        <select bind:value={form.fuso} data-testid="cad-fuso">
          {#each fusos as f (f.id)}
            <option value={f.id}>{f.nome}</option>
          {/each}
        </select>
      </label>
    </div>
    <p class="nota">
      O grid locator posiciona a estação no clima, nos satélites, no APRS e no mapa. Na busca,
      só o nome digitado é enviado ao Open-Meteo.
    </p>
  {/if}

  {#if secoes.includes('hotspot')}
    <div class="linha">
      <label>
        DMR ID (opcional)
        <input
          bind:value={form.dmr}
          inputmode="numeric"
          maxlength="8"
          class="mono"
          data-testid="cad-dmr"
        />
        {#if erros.dmr}<small class="erro">{erros.dmr}</small>{/if}
      </label>
    </div>
    <p class="nota">
      Usado no hotspot e nas redes digitais. Quem não tem hotspot pode deixar em branco.
    </p>
  {/if}
</div>

<style>
  .campos-estacao {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .linha {
    display: flex;
    gap: 10px;
    align-items: flex-start;
  }
  .linha.busca {
    align-items: flex-end;
  }
  label,
  .campo {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-size: 12px;
    color: var(--texto-suave);
  }
  .largo {
    flex: 2;
  }
  .campo {
    flex: none;
  }
  input,
  select {
    min-height: var(--toque);
    min-width: 0;
    padding: 0 10px;
    border: 1px solid var(--borda);
    border-radius: 10px;
    background: var(--fundo);
    color: var(--texto);
    font: inherit;
    font-size: 17px;
  }
  input:focus,
  select:focus {
    outline: 2px solid var(--destaque);
    outline-offset: -1px;
  }
  .opcoes {
    display: flex;
    gap: 4px;
  }
  .opcoes button {
    width: var(--toque);
    height: var(--toque);
    border: 1px solid var(--borda);
    border-radius: 10px;
    background: var(--fundo);
    color: var(--texto-suave);
    font: inherit;
    font-weight: 700;
    cursor: pointer;
  }
  .opcoes button[aria-checked='true'] {
    color: var(--destaque);
    border-color: var(--destaque);
    box-shadow: inset 0 0 0 1px var(--destaque);
  }
  .resultados {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 4px;
    max-height: 150px;
    overflow-y: auto;
  }
  .resultados button {
    width: 100%;
    min-height: 40px;
    display: flex;
    gap: 10px;
    align-items: center;
    padding: 0 12px;
    border: 1px solid var(--borda);
    border-radius: 10px;
    background: var(--fundo-elevado);
    color: var(--texto);
    font: inherit;
    font-size: 14px;
    text-align: left;
    cursor: pointer;
  }
  .resultados span {
    color: var(--texto-suave);
  }
  .resultados .mono {
    margin-left: auto;
  }
  .nota {
    margin: 0;
    font-size: 12px;
    color: var(--texto-fraco);
  }
  .erro {
    color: var(--perigo);
    font-size: 12px;
  }
</style>
