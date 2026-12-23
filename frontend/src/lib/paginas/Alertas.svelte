<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- Central de alertas (seção 17): histórico, confirmação de leitura e preferências. -->
<script lang="ts">
  import { alertas } from '../alertas.svelte';
  import { api } from '../api';
  import { avisos } from '../avisos.svelte';
  import Botao from '../components/Botao.svelte';
  import Chave from '../components/Chave.svelte';
  import { dataCurta, hora, idade } from '../formato';
  import { relogio } from '../relogio.svelte';
  import type { NivelAlerta, PreferenciasAlertas } from '../tipos';

  let { fuso }: { fuso: string } = $props();

  let filtro = $state<'todos' | 'nao_lidos'>('todos');
  let rascunho = $state<PreferenciasAlertas | null>(null);
  let salvando = $state(false);

  $effect(() => {
    if (alertas.preferencias && !rascunho) rascunho = structuredClone($state.snapshot(alertas.preferencias));
  });

  const visiveis = $derived(
    filtro === 'nao_lidos' ? alertas.lista.filter((a) => !a.lido_em) : alertas.lista,
  );
  const alterado = $derived(
    rascunho != null && JSON.stringify(rascunho) !== JSON.stringify(alertas.preferencias),
  );

  const rotulosNivel: Record<NivelAlerta, string> = {
    info: 'Informação',
    atencao: 'Atenção',
    perigo: 'Perigo',
  };

  function alternarCategoria(id: string, ligado: boolean) {
    if (!rascunho) return;
    const desativadas = new Set(rascunho.categorias_desativadas);
    if (ligado) desativadas.delete(id);
    else desativadas.add(id);
    rascunho.categorias_desativadas = [...desativadas].sort();
  }

  async function salvar() {
    if (!rascunho) return;
    salvando = true;
    try {
      await alertas.salvarPreferencias(rascunho);
      rascunho = structuredClone($state.snapshot(alertas.preferencias));
      avisos.mostrar('Preferências de alertas salvas', 'ok');
    } catch (e) {
      avisos.mostrar(`Não foi possível salvar: ${e instanceof Error ? e.message : e}`, 'erro');
    } finally {
      salvando = false;
    }
  }

  async function enviarTeste() {
    try {
      await api.alertaTeste();
    } catch (e) {
      avisos.mostrar(e instanceof Error ? e.message : String(e), 'erro');
    }
  }
</script>

<main class="alertas">
  <section class="historico" aria-label="Histórico de alertas">
    <header>
      <h1>Alertas</h1>
      <div class="filtro" role="tablist" aria-label="Filtro">
        <button role="tab" aria-selected={filtro === 'todos'} onclick={() => (filtro = 'todos')}>
          Todos
        </button>
        <button
          role="tab"
          aria-selected={filtro === 'nao_lidos'}
          onclick={() => (filtro = 'nao_lidos')}
        >
          Não lidos{alertas.naoLidos ? ` (${alertas.naoLidos})` : ''}
        </button>
      </div>
      <Botao onclick={() => alertas.marcarLidos()} disabled={alertas.naoLidos === 0}>
        Marcar todos como lidos
      </Botao>
    </header>

    <ol class="lista">
      {#each visiveis as alerta (alerta.id)}
        <li class="alerta {alerta.nivel}" class:lido={alerta.lido_em}>
          <span class="faixa" aria-hidden="true"></span>
          <div class="corpo">
            <div class="topo">
              <strong>{alerta.titulo}</strong>
              {#if alerta.natureza === 'simulado'}<span class="marca simulado">SIMULADO</span>{/if}
              {#if alerta.silencioso}<span class="marca">silencioso</span>{/if}
            </div>
            {#if alerta.mensagem}<p>{alerta.mensagem}</p>{/if}
            <small>
              {rotulosNivel[alerta.nivel]} · {alerta.categoria_nome} ·
              <span class="mono">
                {dataCurta(new Date(alerta.criado_em), fuso)}
                {hora(new Date(alerta.criado_em), fuso)}
              </span>
              ({idade(new Date(alerta.criado_em), relogio.agora)})
            </small>
          </div>
          {#if !alerta.lido_em}
            <button class="ler" onclick={() => alertas.marcarLidos([alerta.id])}>
              Marcar como lido
            </button>
          {/if}
        </li>
      {:else}
        <li class="vazio">
          {filtro === 'nao_lidos' ? 'Nenhum alerta por ler.' : 'Nenhum alerta até agora.'}
        </li>
      {/each}
    </ol>
  </section>

  <aside class="preferencias" aria-label="Preferências de alertas">
    <div class="rolagem">
    {#if rascunho}
      <h2>Como avisar</h2>
      <Chave
        rotulo="Som"
        descricao="Bipes nesta tela quando chega um alerta"
        ligado={rascunho.som}
        onmudar={(v) => rascunho && (rascunho.som = v)}
      />
      <Chave
        rotulo="Horário de silêncio"
        descricao="Guarda no histórico sem tocar; não vale para segurança"
        ligado={rascunho.silencio.ativo}
        onmudar={(v) => rascunho && (rascunho.silencio.ativo = v)}
      />
      {#if rascunho.silencio.ativo}
        <div class="horario">
          <label>Das <input type="time" bind:value={rascunho.silencio.inicio} /></label>
          <label>às <input type="time" bind:value={rascunho.silencio.fim} /></label>
        </div>
      {/if}

      <h2>Categorias</h2>
      {#each alertas.categorias as categoria (categoria.id)}
        <Chave
          rotulo={categoria.nome}
          descricao={categoria.seguranca
            ? 'Segurança: sempre ativo, nunca silenciado'
            : categoria.descricao}
          ligado={categoria.seguranca || !rascunho.categorias_desativadas.includes(categoria.id)}
          bloqueado={categoria.seguranca}
          onmudar={(v) => alternarCategoria(categoria.id, v)}
        />
      {/each}
    {/if}
    </div>
    <div class="acoes">
      <Botao onclick={enviarTeste}>Enviar alerta de teste</Botao>
      <Botao variante="primario" onclick={salvar} disabled={!alterado || salvando}>Salvar</Botao>
    </div>
  </aside>
</main>

<style>
  .alertas {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 1.65fr 1fr;
    gap: var(--espaco);
    padding: var(--espaco);
  }
  .historico,
  .preferencias {
    min-height: 0;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: var(--fundo-cartao);
  }
  .historico {
    display: flex;
    flex-direction: column;
  }
  header {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px 16px;
    border-bottom: 1px solid var(--borda);
  }
  h1 {
    margin: 0;
    font-size: 22px;
    margin-right: auto;
  }
  .filtro {
    display: flex;
    padding: 3px;
    border-radius: 12px;
    background: var(--fundo-elevado);
    border: 1px solid var(--borda);
  }
  .filtro button {
    min-height: 42px;
    padding: 0 14px;
    border: 0;
    border-radius: 9px;
    background: none;
    color: var(--texto-suave);
    font: inherit;
    cursor: pointer;
  }
  .filtro [aria-selected='true'] {
    background: var(--fundo-cartao);
    color: var(--texto);
    font-weight: 600;
  }
  .lista {
    flex: 1;
    min-height: 0;
    overflow: auto;
    margin: 0;
    padding: 8px;
    list-style: none;
  }
  .alerta {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 12px;
    border-radius: 12px;
  }
  .alerta + .alerta {
    margin-top: 4px;
  }
  .alerta:not(.lido) {
    background: var(--fundo-elevado);
  }
  .faixa {
    align-self: stretch;
    width: 4px;
    border-radius: 2px;
    background: var(--destaque);
  }
  .atencao .faixa {
    background: var(--alerta);
  }
  .perigo .faixa {
    background: var(--perigo);
  }
  .lido .faixa {
    opacity: 0.35;
  }
  .corpo {
    flex: 1;
    min-width: 0;
  }
  .topo {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .lido strong {
    font-weight: 500;
    color: var(--texto-suave);
  }
  .corpo p {
    margin: 2px 0;
    color: var(--texto-suave);
    font-size: 14px;
  }
  small {
    font-size: 12px;
    color: var(--texto-fraco);
  }
  .marca {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
    padding: 2px 6px;
    border-radius: 6px;
    border: 1px solid var(--borda);
    color: var(--texto-fraco);
  }
  .marca.simulado {
    border-color: var(--ambar);
    color: var(--ambar);
  }
  .ler {
    flex-shrink: 0;
    min-height: var(--toque);
    padding: 0 12px;
    border: 1px solid var(--borda);
    border-radius: 10px;
    background: none;
    color: var(--texto-suave);
    font: inherit;
    font-size: 13px;
    cursor: pointer;
  }
  .vazio {
    padding: 32px;
    text-align: center;
    color: var(--texto-fraco);
  }
  .preferencias {
    display: flex;
    flex-direction: column;
  }
  .rolagem {
    flex: 1;
    min-height: 0;
    overflow: auto;
    padding: 4px 16px 8px;
  }
  h2 {
    margin: 14px 0 2px;
    font-size: 13px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--texto-suave);
  }
  .horario {
    display: flex;
    gap: 12px;
    padding-bottom: 6px;
  }
  .horario label {
    display: flex;
    align-items: center;
    gap: 6px;
    color: var(--texto-suave);
  }
  input[type='time'] {
    min-height: 44px;
    padding: 0 8px;
    border-radius: 10px;
    border: 1px solid var(--borda);
    background: var(--fundo-elevado);
    color: var(--texto);
    font: inherit;
  }
  .acoes {
    display: flex;
    justify-content: space-between;
    gap: 8px;
    padding: 12px 16px;
    border-top: 1px solid var(--borda);
  }
</style>
