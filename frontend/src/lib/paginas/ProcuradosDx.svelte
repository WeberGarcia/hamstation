<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Procurados (Fase 4, entrega 4d): indicativos e países que o operador quer
  trabalhar. Quando um deles aparece no DX Cluster, a central de alertas
  avisa (categoria DX); quando o seu indicativo é spotado, avisa em
  "Fui spotado". As regras ficam no backend (procurados.py); aqui só se
  edita a lista.
-->
<script lang="ts">
  import { onMount } from 'svelte';

  import { api } from '../api';
  import { avisos } from '../avisos.svelte';
  import Botao from '../components/Botao.svelte';
  import Chave from '../components/Chave.svelte';
  import { FAIXAS_HF, alternar, corFaixa, limparIndicativo } from '../dx';
  import { dx } from '../dx.svelte';
  import type { ProcuradosDx } from '../tipos';

  let rascunho = $state<ProcuradosDx>(structuredClone($state.snapshot(dx.procurados)));
  let paises = $state<string[]>([]);
  let novoIndicativo = $state('');
  let novoPais = $state('');
  let salvando = $state(false);

  const alterado = $derived(JSON.stringify(rascunho) !== JSON.stringify(dx.procurados));
  const indicativoValido = $derived(limparIndicativo(novoIndicativo));
  const paisValido = $derived(
    paises.find((p) => p.toLocaleLowerCase('pt-BR') === novoPais.trim().toLocaleLowerCase('pt-BR')) ??
      null,
  );
  const sugestoes = $derived(
    novoPais.trim().length < 2
      ? []
      : paises
          .filter(
            (p) =>
              p.toLocaleLowerCase('pt-BR').includes(novoPais.trim().toLocaleLowerCase('pt-BR')) &&
              !rascunho.paises.includes(p),
          )
          .slice(0, 6),
  );

  const INTERVALOS = [15, 30, 60, 120];

  onMount(async () => {
    try {
      paises = await api.paisesDx();
    } catch {
      /* sem a lista, o país ainda pode ser digitado */
    }
  });

  function adicionarIndicativo(evento: SubmitEvent) {
    evento.preventDefault();
    if (!indicativoValido) return;
    if (!rascunho.indicativos.includes(indicativoValido)) {
      rascunho.indicativos = [...rascunho.indicativos, indicativoValido];
    }
    novoIndicativo = '';
  }

  function adicionarPais(nome: string) {
    if (!rascunho.paises.includes(nome)) rascunho.paises = [...rascunho.paises, nome];
    novoPais = '';
  }

  function enviarPais(evento: SubmitEvent) {
    evento.preventDefault();
    const nome = paisValido ?? (sugestoes.length === 1 ? sugestoes[0] : null);
    if (nome) adicionarPais(nome);
  }

  async function salvar() {
    salvando = true;
    try {
      await dx.salvarProcurados($state.snapshot(rascunho));
      rascunho = structuredClone($state.snapshot(dx.procurados));
      avisos.mostrar('Procurados salvos', 'ok');
    } catch (e) {
      avisos.mostrar(e instanceof Error ? e.message : String(e), 'erro', 8000);
    } finally {
      salvando = false;
    }
  }
</script>

<div class="procurados">
  <section class="cartao" aria-label="Indicativos procurados">
    <header>
      <h2>Indicativos</h2>
      <small>{rascunho.indicativos.length}</small>
    </header>
    <form onsubmit={adicionarIndicativo}>
      <input
        bind:value={novoIndicativo}
        placeholder="Ex.: VP8ABC ou 3Y0*"
        autocapitalize="characters"
        autocomplete="off"
        spellcheck="false"
        maxlength="21"
        aria-label="Indicativo procurado"
        data-testid="novo-indicativo"
      />
      <Botao type="submit" variante="primario" disabled={!indicativoValido}>Adicionar</Botao>
    </form>
    <p class="dica">Use * no fim para um prefixo: 3Y0* pega 3Y0J e 3Y0X.</p>
    <ul class="chips" data-testid="lista-indicativos">
      {#each rascunho.indicativos as ind (ind)}
        <li>
          <span class="mono">{ind}</span>
          <button
            aria-label="Remover {ind}"
            onclick={() => (rascunho.indicativos = rascunho.indicativos.filter((x) => x !== ind))}
            >×</button
          >
        </li>
      {:else}
        <li class="vazio">Nenhum indicativo.</li>
      {/each}
    </ul>
  </section>

  <section class="cartao" aria-label="Países procurados">
    <header>
      <h2>Países (DXCC)</h2>
      <small>{rascunho.paises.length}</small>
    </header>
    <form onsubmit={enviarPais}>
      <input
        bind:value={novoPais}
        placeholder={paises.length ? 'Digite parte do nome' : 'Aguardando o cty.dat'}
        autocomplete="off"
        spellcheck="false"
        aria-label="País procurado"
        data-testid="novo-pais"
      />
      <Botao type="submit" variante="primario" disabled={!paisValido && sugestoes.length !== 1}>
        Adicionar
      </Botao>
    </form>
    {#if sugestoes.length}
      <div class="sugestoes" role="listbox" aria-label="Países encontrados">
        {#each sugestoes as p (p)}
          <button role="option" aria-selected="false" onclick={() => adicionarPais(p)}>{p}</button>
        {/each}
      </div>
    {:else}
      <p class="dica">Nomes como no cty.dat de AD1C (em inglês), por exemplo Japan.</p>
    {/if}
    <ul class="chips" data-testid="lista-paises">
      {#each rascunho.paises as p (p)}
        <li>
          <span>{p}</span>
          <button
            aria-label="Remover {p}"
            onclick={() => (rascunho.paises = rascunho.paises.filter((x) => x !== p))}>×</button
          >
        </li>
      {:else}
        <li class="vazio">Nenhum país.</li>
      {/each}
    </ul>
  </section>

  <section class="cartao opcoes" aria-label="Opções dos alertas de DX">
    <header>
      <h2>Avisar em</h2>
      <small>{rascunho.faixas.length ? rascunho.faixas.join(', ') : 'todas as bandas'}</small>
    </header>
    <div class="faixas">
      {#each FAIXAS_HF as f (f)}
        <button
          aria-pressed={rascunho.faixas.includes(f)}
          style:--cor={corFaixa(f)}
          onclick={() => (rascunho.faixas = alternar(rascunho.faixas, f))}>{f}</button
        >
      {/each}
    </div>
    <Chave
      ligado={rascunho.incluir_skimmers}
      rotulo="Incluir skimmers (RBN)"
      descricao="Spots automáticos também avisam"
      onmudar={(v) => (rascunho.incluir_skimmers = v)}
    />
    <Chave
      ligado={rascunho.avisar_spotado}
      rotulo="Avisar quando eu for spotado"
      descricao="Uma vez por banda no intervalo"
      onmudar={(v) => (rascunho.avisar_spotado = v)}
    />
    <div class="intervalo" role="group" aria-label="Repetir o aviso do mesmo indicativo">
      <small>Repetir o mesmo aviso depois de</small>
      <div>
        {#each INTERVALOS as m (m)}
          <button aria-pressed={rascunho.intervalo_min === m} onclick={() => (rascunho.intervalo_min = m)}>
            {m < 60 ? `${m} min` : `${m / 60} h`}
          </button>
        {/each}
      </div>
    </div>
    <div class="acoes">
      <Botao
        variante="primario"
        disabled={!alterado || salvando}
        onclick={salvar}
        data-testid="salvar-procurados">Salvar</Botao
      >
    </div>
  </section>
</div>

<style>
  .procurados {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) 300px;
    gap: 8px;
  }
  .cartao {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-height: 0;
    padding: 10px 12px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: linear-gradient(180deg, var(--fundo-cartao), var(--fundo-elevado));
  }
  header {
    display: flex;
    align-items: baseline;
    gap: 8px;
  }
  h2 {
    margin: 0 auto 0 0;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--texto-suave);
  }
  small {
    font-size: 12px;
    color: var(--texto-suave);
  }
  form {
    display: flex;
    gap: 6px;
  }
  input {
    flex: 1;
    min-width: 0;
    min-height: var(--toque);
    padding: 0 12px;
    border: 1px solid var(--borda);
    border-radius: 10px;
    background: var(--fundo);
    color: var(--texto);
    font: inherit;
    font-size: 16px;
  }
  input:focus {
    outline: 2px solid var(--destaque);
    outline-offset: -1px;
  }
  .dica {
    margin: 0;
    font-size: 12px;
    color: var(--texto-fraco);
  }
  .chips {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
    display: flex;
    flex-wrap: wrap;
    align-content: flex-start;
    gap: 6px;
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .chips li {
    display: flex;
    align-items: center;
    gap: 2px;
    padding-left: 12px;
    border: 1px solid var(--destaque);
    border-radius: 999px;
    background: color-mix(in srgb, var(--destaque) 10%, transparent);
    font-weight: 600;
  }
  .chips li.vazio {
    padding: 8px 0;
    border: 0;
    background: none;
    font-weight: 400;
    color: var(--texto-fraco);
  }
  .chips button {
    width: 40px;
    height: 40px;
    border: 0;
    border-radius: 50%;
    background: none;
    color: var(--texto-suave);
    font-size: 20px;
    cursor: pointer;
  }
  .sugestoes {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .sugestoes button,
  .faixas button,
  .intervalo button {
    min-height: 40px;
    padding: 0 12px;
    border: 1px solid var(--borda);
    border-radius: 999px;
    background: var(--fundo-elevado);
    color: var(--texto);
    font: inherit;
    font-weight: 600;
    cursor: pointer;
  }
  .faixas {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 4px;
  }
  .faixas button {
    padding: 0;
    color: var(--texto-suave);
  }
  .faixas button[aria-pressed='true'] {
    border-color: var(--cor);
    color: var(--cor);
    background: color-mix(in srgb, var(--cor) 14%, transparent);
  }
  .intervalo div {
    display: flex;
    gap: 4px;
    margin-top: 4px;
  }
  .intervalo button {
    flex: 1;
    padding: 0;
  }
  .intervalo button[aria-pressed='true'] {
    border-color: var(--destaque);
    color: var(--destaque);
  }
  .acoes {
    display: flex;
    justify-content: flex-end;
    margin-top: auto;
  }
</style>
