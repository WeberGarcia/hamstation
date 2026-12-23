<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<script lang="ts">
  import { onMount } from 'svelte';

  import { acesso } from '../acesso.svelte';
  import { api } from '../api';
  import { deCadastro, nomeFuso, paraCadastro, validar, type FormEstacao } from '../cadastro';
  import CamposEstacao from '../components/CamposEstacao.svelte';
  import { avisos } from '../avisos.svelte';
  import Botao from '../components/Botao.svelte';
  import Dialogo from '../components/Dialogo.svelte';
  import Icone from '../components/Icone.svelte';
  import type { NomeIcone } from '../components/icones';
  import { navegacao } from '../navegacao.svelte';
  import {
    preferencias,
    type ModoNoturno,
    type TecladoTela,
    type Tema,
  } from '../preferencias.svelte';
  import type { Estacao, Tela } from '../tipos';

  let {
    estacao,
    versao,
    onsalvar,
  }: { estacao: Estacao | null; versao: string; onsalvar?: () => Promise<void> } = $props();

  // Edição do cadastro (R5): só o administrador.
  let editando = $state<FormEstacao | null>(null);
  let mostrarErros = $state(false);
  let salvando = $state(false);
  const errosEdicao = $derived(editando ? validar(editando) : {});

  function editar() {
    if (!estacao) return;
    editando = deCadastro(estacao);
    mostrarErros = false;
  }

  async function salvar() {
    if (!editando) return;
    if (Object.keys(errosEdicao).length) {
      mostrarErros = true;
      return;
    }
    salvando = true;
    try {
      await api.editarEstacao(paraCadastro(editando));
      editando = null;
      await onsalvar?.();
      avisos.mostrar('Cadastro da estação salvo.', 'ok', 5000);
    } catch (e) {
      avisos.mostrar((e as Error).message, 'erro', 8000);
    } finally {
      salvando = false;
    }
  }

  let confirmandoRestaurar = $state(false);
  let tela = $state<Tela | null>(null);
  let brilhoHw = $state(100);

  onMount(async () => {
    try {
      tela = await api.tela();
      if (tela.brilho != null) brilhoHw = tela.brilho;
    } catch {
      tela = null;
    }
  });

  async function aplicarBrilhoHw() {
    try {
      tela = await api.definirBrilho(brilhoHw);
    } catch (e) {
      avisos.mostrar(e instanceof Error ? e.message : String(e), 'erro', 8000);
    }
  }

  const modosNoturno: { id: ModoNoturno; titulo: string }[] = [
    { id: 'desligado', titulo: 'Desligado' },
    { id: 'ligado', titulo: 'Ligado' },
    { id: 'horario', titulo: 'Por horário' },
  ];
  const tempos = [
    { min: 0, titulo: 'Nunca' },
    { min: 5, titulo: '5 min' },
    { min: 15, titulo: '15 min' },
    { min: 30, titulo: '30 min' },
  ];

  const temas: { id: Tema; titulo: string; icone: NomeIcone; dica: string }[] = [
    { id: 'escuro', titulo: 'Escuro', icone: 'lua', dica: 'Ideal para a estação e à noite' },
    { id: 'claro', titulo: 'Claro', icone: 'sol', dica: 'Para ambientes bem iluminados' },
    { id: 'automatico', titulo: 'Automático', icone: 'auto', dica: 'Segue o sistema' },
  ];

  const teclados: { id: TecladoTela; titulo: string }[] = [
    { id: 'automatico', titulo: 'Automático' },
    { id: 'sempre', titulo: 'Sempre' },
    { id: 'nunca', titulo: 'Nunca' },
  ];

  function escolherTema(tema: Tema) {
    preferencias.definirTema(tema);
    const nome = temas.find((t) => t.id === tema)?.titulo ?? tema;
    avisos.mostrar(`Tema ${nome.toLowerCase()} aplicado`, 'ok');
  }

  function restaurar() {
    preferencias.restaurar();
    confirmandoRestaurar = false;
    avisos.mostrar('Preferências desta tela restauradas', 'ok');
  }
</script>

<main class="configuracoes">
  <h1>Configurações</h1>

  <div class="grade">
    <section class="cartao">
      <h2>Aparência</h2>
      <div class="temas" role="radiogroup" aria-label="Tema">
        {#each temas as tema (tema.id)}
          <button
            class="tema"
            role="radio"
            aria-checked={preferencias.tema === tema.id}
            onclick={() => escolherTema(tema.id)}
          >
            <Icone nome={tema.icone} tamanho={26} />
            <strong>{tema.titulo}</strong>
            <small>{tema.dica}</small>
          </button>
        {/each}
      </div>
      <p class="nota">Cada tela guarda as próprias preferências, no próprio navegador.</p>
      <Botao variante="perigo" onclick={() => (confirmandoRestaurar = true)}>
        Restaurar preferências desta tela
      </Botao>
    </section>

    <section class="cartao" aria-label="Tela">
      <h2>Tela</h2>
      <label class="rotulo primeiro" for="brilho">
        Brilho
        <span class="mono">{tela?.disponivel ? brilhoHw : preferencias.brilhoSoftware}%</span>
      </label>
      {#if tela?.disponivel}
        <input
          id="brilho"
          type="range"
          min="10"
          max="100"
          step="5"
          bind:value={brilhoHw}
          onchange={aplicarBrilhoHw}
        />
        <small class="nota bloco">Luz de fundo da tela ({tela.dispositivo}).</small>
      {:else}
        <input
          id="brilho"
          type="range"
          min="20"
          max="100"
          step="5"
          value={preferencias.brilhoSoftware}
          oninput={(e) => preferencias.definir({ brilhoSoftware: Number(e.currentTarget.value) })}
        />
        <small class="nota bloco">Escurecimento da imagem: esta tela não tem controle de luz de fundo.</small>
      {/if}

      <span class="rotulo">Modo noturno</span>
      <div class="segmentos" role="radiogroup" aria-label="Modo noturno">
        {#each modosNoturno as modo (modo.id)}
          <button
            role="radio"
            aria-checked={preferencias.noturno === modo.id}
            onclick={() => preferencias.definir({ noturno: modo.id })}>{modo.titulo}</button
          >
        {/each}
      </div>
      {#if preferencias.noturno === 'horario'}
        <div class="horario">
          <label>
            Das
            <input
              type="time"
              value={preferencias.noturnoInicio}
              onchange={(e) => preferencias.definir({ noturnoInicio: e.currentTarget.value })}
            />
          </label>
          <label>
            às
            <input
              type="time"
              value={preferencias.noturnoFim}
              onchange={(e) => preferencias.definir({ noturnoFim: e.currentTarget.value })}
            />
          </label>
        </div>
      {/if}

      <span class="rotulo">Descanso de tela sem toque</span>
      <div class="segmentos" role="radiogroup" aria-label="Descanso de tela">
        {#each tempos as tempo (tempo.min)}
          <button
            role="radio"
            aria-checked={preferencias.descansoMin === tempo.min}
            onclick={() => preferencias.definir({ descansoMin: tempo.min })}>{tempo.titulo}</button
          >
        {/each}
      </div>

      <span class="rotulo">Teclado na tela</span>
      <div class="segmentos" role="radiogroup" aria-label="Teclado na tela">
        {#each teclados as t (t.id)}
          <button
            role="radio"
            aria-checked={preferencias.tecladoTela === t.id}
            onclick={() => preferencias.definir({ tecladoTela: t.id })}>{t.titulo}</button
          >
        {/each}
      </div>
    </section>

    <div class="coluna">
    <section class="cartao">
      <h2>Estação</h2>
      {#if estacao}
        <dl>
          <dt>Operador</dt>
          <dd>{estacao.operador}</dd>
          <dt>Indicativo</dt>
          <dd class="mono">{estacao.indicativo}</dd>
          <dt>Localidade</dt>
          <dd>{[estacao.cidade, estacao.estado, estacao.pais].filter(Boolean).join(', ')}</dd>
          <dt>Grid locator</dt>
          <dd class="mono">{estacao.grid_locator ?? '—'}</dd>
          <dt>Fuso horário</dt>
          <dd>{nomeFuso(estacao.fuso_horario)}</dd>
        </dl>
      {/if}
      {#if acesso.pode('administrador')}
        <Botao onclick={editar} data-testid="estacao-editar">Editar cadastro</Botao>
      {:else}
        <p class="nota">Para editar o cadastro, entre como administrador (Hotspot → Acesso).</p>
      {/if}
    </section>

    <section class="cartao">
      <h2>Sistema</h2>
      <button class="item" onclick={() => navegacao.ir('fontes')}>
        <Icone nome="fontes" tamanho={22} />
        <span>
          <strong>Fontes de dados</strong>
          <small>Estado de cada serviço e sensor usado pela estação</small>
        </span>
      </button>
      <p class="sobre">
        HamStation Hub <span class="mono">{versao}</span><br />
        Software livre sob a licença GPL-3.0-or-later.
      </p>
    </section>
    </div>
  </div>
</main>

{#if confirmandoRestaurar}
  <Dialogo
    titulo="Restaurar preferências?"
    textoConfirmar="Restaurar"
    variante="perigo"
    onconfirmar={restaurar}
    oncancelar={() => (confirmandoRestaurar = false)}
  >
    O tema e as demais preferências desta tela voltam ao padrão. Os dados da estação não mudam.
  </Dialogo>
{/if}

{#if editando}
  <div class="edicao" role="dialog" aria-modal="true" aria-label="Editar o cadastro da estação">
    <section class="cartao" data-testid="estacao-edicao">
      <h2>Cadastro da estação</h2>
      <div class="rolar">
        <CamposEstacao bind:form={editando} erros={mostrarErros ? errosEdicao : {}} />
      </div>
      <div class="acoes">
        <Botao disabled={salvando} onclick={() => (editando = null)}>Cancelar</Botao>
        <Botao variante="primario" disabled={salvando} onclick={salvar} data-testid="estacao-salvar">
          {salvando ? 'Salvando…' : 'Salvar'}
        </Botao>
      </div>
    </section>
  </div>
{/if}

<style>
  .edicao {
    position: fixed;
    inset: 0;
    z-index: 50;
    display: grid;
    place-items: center;
    padding: 12px;
    background: color-mix(in srgb, #000 55%, transparent);
  }
  .edicao .cartao {
    width: min(760px, 100%);
    max-height: calc(100vh - 24px);
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .edicao .rolar {
    min-height: 0;
    overflow-y: auto;
  }
  .edicao .acoes {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
  }
  .configuracoes {
    flex: 1;
    min-height: 0;
    overflow: auto;
    padding: var(--espaco) 20px;
  }
  h1 {
    margin: 0 0 12px;
    font-size: 24px;
  }
  .grade {
    display: grid;
    grid-template-columns: 1.15fr 1fr 1fr;
    gap: var(--espaco);
    align-items: start;
  }
  .bloco {
    display: block;
  }
  .coluna {
    display: grid;
    gap: var(--espaco);
  }
  .rotulo {
    display: flex;
    justify-content: space-between;
    margin: 12px 0 6px;
    font-weight: 600;
  }
  .rotulo.primeiro {
    margin-top: 0;
  }
  input[type='range'] {
    width: 100%;
    height: 32px;
    accent-color: var(--destaque);
  }
  .segmentos {
    display: flex;
    padding: 3px;
    border-radius: 12px;
    border: 1px solid var(--borda);
    background: var(--fundo-elevado);
  }
  .segmentos button {
    flex: 1;
    min-height: 42px;
    border: 0;
    border-radius: 9px;
    background: none;
    color: var(--texto-suave);
    font: inherit;
    font-size: 14px;
    cursor: pointer;
  }
  .segmentos [aria-checked='true'] {
    background: var(--fundo-cartao);
    color: var(--destaque);
    font-weight: 600;
    box-shadow: 0 1px 3px rgb(0 0 0 / 20%);
  }
  .horario {
    display: flex;
    gap: 12px;
    margin-top: 8px;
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
  .cartao {
    padding: 16px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: var(--fundo-cartao);
  }
  h2 {
    margin: 0 0 12px;
    font-size: 13px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--texto-suave);
  }
  .temas {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
  }
  .tema {
    display: grid;
    justify-items: center;
    gap: 4px;
    min-height: 104px;
    padding: 12px 8px;
    border-radius: 12px;
    border: 2px solid var(--borda);
    background: var(--fundo-elevado);
    color: var(--texto);
    font: inherit;
    cursor: pointer;
  }
  .tema[aria-checked='true'] {
    border-color: var(--destaque);
    color: var(--destaque);
  }
  .tema small {
    font-size: 11px;
    color: var(--texto-fraco);
    text-align: center;
  }
  .nota {
    font-size: 13px;
    color: var(--texto-fraco);
  }
  dl {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 8px 12px;
    margin: 0;
  }
  dt {
    color: var(--texto-fraco);
  }
  dd {
    margin: 0;
  }
  .item {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    min-height: 64px;
    padding: 8px 12px;
    border-radius: 12px;
    border: 1px solid var(--borda);
    background: var(--fundo-elevado);
    color: var(--texto);
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .item :global(svg) {
    color: var(--destaque);
    flex-shrink: 0;
  }
  .item small {
    display: block;
    color: var(--texto-fraco);
    font-size: 12px;
  }
  .sobre {
    margin: 16px 0 0;
    font-size: 13px;
    color: var(--texto-suave);
  }
</style>
