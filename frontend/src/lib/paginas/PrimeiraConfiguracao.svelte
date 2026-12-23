<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Assistente de primeira configuração (R13; ADR 0008).

  Uma instalação nova não sai no nome de ninguém: até aqui ser concluído, a
  estação não tem operador, indicativo nem cidade. As etapas pedem quem vai
  usar, a localização, o DMR ID (opcional) e o administrador, e no fim mostram
  tudo para revisar. Só funciona na tela da própria estação; pela rede, a
  página explica o porquê. Em instalações antigas que já têm administrador,
  a etapa do administrador pede o login dele.
-->
<script lang="ts">
  import { acesso } from '../acesso.svelte';
  import { api } from '../api';
  import { avisos } from '../avisos.svelte';
  import Botao from '../components/Botao.svelte';
  import CamposEstacao from '../components/CamposEstacao.svelte';
  import { formVazio, nomeFuso, paraCadastro, validar, type FormEstacao } from '../cadastro';

  let { onconcluir }: { onconcluir: () => void } = $props();

  const ETAPAS = ['Boas-vindas', 'Estação', 'Localização', 'Hotspot', 'Administrador', 'Revisar'];
  let etapa = $state(0);
  let form = $state<FormEstacao>(formVazio());
  let mostrarErros = $state(false);
  let nome = $state('');
  let senha = $state('');
  let repetir = $state('');
  let ocupado = $state(false);
  let erro = $state('');

  const nestaEstacao = $derived(acesso.estado?.nesta_estacao ?? false);
  const existeAdmin = $derived(acesso.estado?.existe_administrador ?? false);
  const logado = $derived(acesso.pode('administrador'));
  const erros = $derived(validar(form));
  const errosVisiveis = $derived(mostrarErros ? erros : {});

  /** Campos de cada etapa: só avança quando os dela estão certos. */
  const CAMPOS: Record<number, (keyof FormEstacao)[]> = {
    1: ['operador', 'indicativo'],
    2: ['cidade', 'grid'],
    3: ['dmr'],
  };
  const etapaOk = $derived.by(() => {
    if (CAMPOS[etapa]) return CAMPOS[etapa].every((c) => !erros[c]);
    if (etapa === 4) {
      if (existeAdmin) return logado;
      return nome.trim().length >= 3 && senha.length >= 10 && senha === repetir;
    }
    return true;
  });

  function avancar() {
    if (!etapaOk) {
      mostrarErros = true;
      return;
    }
    mostrarErros = false;
    erro = '';
    etapa = Math.min(etapa + 1, ETAPAS.length - 1);
  }

  async function entrar() {
    ocupado = true;
    erro = '';
    try {
      await acesso.entrar(nome.trim(), senha);
      senha = '';
    } catch (e) {
      erro = (e as Error).message;
    } finally {
      ocupado = false;
    }
  }

  async function concluir() {
    ocupado = true;
    erro = '';
    try {
      const r = await api.primeiraConfiguracao(
        paraCadastro(form),
        existeAdmin ? null : { nome: nome.trim(), senha },
      );
      if (r.acesso) acesso.usar(r.acesso);
      senha = '';
      repetir = '';
      avisos.mostrar(`Estação ${r.estacao.indicativo} configurada.`, 'ok', 6000);
      onconcluir();
    } catch (e) {
      erro = (e as Error).message;
    } finally {
      ocupado = false;
    }
  }
</script>

<div class="assistente" data-testid="primeira-configuracao">
  <aside>
    <h1>Primeira configuração</h1>
    <ol>
      {#each ETAPAS as nomeEtapa, i (nomeEtapa)}
        <li class:atual={i === etapa} class:feita={i < etapa}>{nomeEtapa}</li>
      {/each}
    </ol>
  </aside>

  <section class="cartao">
    {#if !nestaEstacao}
      <h2>Configure na tela da estação</h2>
      <p data-testid="config-so-na-estacao">
        Esta estação ainda não foi configurada. Por segurança, a primeira configuração só pode ser
        feita na tela da própria estação (o Raspberry Pi), para que ninguém pela rede cadastre a
        estação antes do dono.
      </p>
    {:else if etapa === 0}
      <h2>Bem-vindo ao HamStation Hub</h2>
      <p>
        Vamos cadastrar quem vai usar esta estação: operador, indicativo, localização e o
        administrador que libera o TX do hotspot. Leva uns dois minutos.
      </p>
      <p class="nota">
        Os dados ficam só nesta estação, no arquivo <span class="mono">estacao.json</span>. Dá para
        mudar depois em Configurações.
      </p>
    {:else if etapa === 1}
      <h2>Quem vai usar a estação</h2>
      <CamposEstacao bind:form erros={errosVisiveis} secoes={['estacao']} />
      <p class="nota">A classe da licença é opcional aqui; o hotspot pede de novo ao liberar o TX.</p>
    {:else if etapa === 2}
      <h2>Onde fica a estação</h2>
      <CamposEstacao bind:form erros={errosVisiveis} secoes={['local']} />
    {:else if etapa === 3}
      <h2>Hotspot e redes digitais</h2>
      <CamposEstacao bind:form erros={errosVisiveis} secoes={['hotspot']} />
    {:else if etapa === 4}
      {#if existeAdmin}
        <h2>Entre como administrador</h2>
        {#if logado}
          <p data-testid="config-admin-logado">
            Conectado como <strong>{acesso.estado?.usuario}</strong>.
          </p>
        {:else}
          <p class="nota">Esta estação já tem administrador. Entre com ele para concluir.</p>
          <div class="linha">
            <label>Usuário <input bind:value={nome} autocomplete="username" /></label>
            <label>
              Senha
              <input type="password" bind:value={senha} autocomplete="current-password" />
            </label>
          </div>
          <Botao variante="primario" disabled={ocupado || !nome || !senha} onclick={entrar}>
            Entrar
          </Botao>
        {/if}
      {:else}
        <h2>Administrador da estação</h2>
        <p class="nota">
          É quem libera o TX do hotspot e cria outros usuários. Use uma senha de pelo menos 10
          caracteres.
        </p>
        <div class="linha">
          <label>
            Usuário
            <input
              bind:value={nome}
              maxlength="40"
              autocomplete="username"
              data-testid="config-admin-nome"
            />
          </label>
          <label>
            Senha
            <input
              type="password"
              bind:value={senha}
              autocomplete="new-password"
              data-testid="config-admin-senha"
            />
          </label>
          <label>
            Repita a senha
            <input
              type="password"
              bind:value={repetir}
              autocomplete="new-password"
              data-testid="config-admin-repetir"
            />
          </label>
        </div>
        {#if mostrarErros && !etapaOk}
          <small class="erro">
            {senha !== repetir
              ? 'As senhas não conferem.'
              : 'Usuário com 3 ou mais letras e senha com 10 ou mais caracteres.'}
          </small>
        {/if}
      {/if}
    {:else}
      <h2>Revise antes de concluir</h2>
      <dl class="revisao" data-testid="config-revisao">
        <dt>Operador</dt><dd>{form.operador}</dd>
        <dt>Indicativo</dt><dd class="mono">{form.indicativo.toUpperCase()}</dd>
        <dt>Classe</dt><dd>{form.classe || '—'}</dd>
        <dt>Localidade</dt><dd>{[form.cidade, form.estado, form.pais].filter(Boolean).join(', ')}</dd>
        <dt>Grid locator</dt><dd class="mono">{form.grid || '—'}</dd>
        <dt>Fuso horário</dt><dd>{nomeFuso(form.fuso)}</dd>
        <dt>DMR ID</dt><dd class="mono">{form.dmr || '—'}</dd>
        <dt>Administrador</dt><dd>{existeAdmin ? acesso.estado?.usuario : nome}</dd>
      </dl>
    {/if}

    {#if erro}<p class="erro" data-testid="config-erro">{erro}</p>{/if}

    {#if nestaEstacao}
      <div class="botoes">
        {#if etapa > 0}
          <Botao disabled={ocupado} onclick={() => (etapa -= 1)}>Voltar</Botao>
        {/if}
        {#if etapa < ETAPAS.length - 1}
          <Botao variante="primario" disabled={ocupado} onclick={avancar} data-testid="config-avancar">
            {etapa === 0 ? 'Começar' : 'Avançar'}
          </Botao>
        {:else}
          <Botao variante="primario" disabled={ocupado} onclick={concluir} data-testid="config-concluir">
            {ocupado ? 'Salvando…' : 'Concluir'}
          </Botao>
        {/if}
      </div>
    {/if}
  </section>
</div>

<style>
  .assistente {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 210px minmax(0, 1fr);
    gap: var(--espaco);
    padding: var(--espaco);
  }
  aside h1 {
    margin: 4px 0 12px;
    font-size: 18px;
  }
  ol {
    margin: 0;
    padding: 0;
    list-style: none;
    counter-reset: etapa;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  li {
    counter-increment: etapa;
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 34px;
    font-size: 14px;
    color: var(--texto-fraco);
  }
  li::before {
    content: counter(etapa);
    display: grid;
    place-items: center;
    width: 26px;
    height: 26px;
    border-radius: 50%;
    border: 1px solid var(--borda);
    font-size: 12px;
    font-weight: 700;
  }
  li.feita {
    color: var(--texto-suave);
  }
  li.feita::before {
    content: '✓';
    color: var(--ok);
    border-color: var(--ok);
  }
  li.atual {
    color: var(--destaque);
    font-weight: 600;
  }
  li.atual::before {
    border-color: var(--destaque);
    color: var(--destaque);
  }
  .cartao {
    display: flex;
    flex-direction: column;
    gap: 10px;
    min-height: 0;
    overflow-y: auto;
    padding: 14px 18px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: linear-gradient(180deg, var(--fundo-cartao), var(--fundo-elevado));
  }
  h2 {
    margin: 0;
    font-size: 20px;
  }
  p {
    margin: 0;
    line-height: 1.45;
  }
  .nota {
    font-size: 13px;
    color: var(--texto-fraco);
  }
  .linha {
    display: flex;
    gap: 10px;
  }
  label {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-size: 12px;
    color: var(--texto-suave);
  }
  input {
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
  .revisao {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 4px 16px;
    margin: 0;
    font-size: 15px;
  }
  .revisao dt {
    color: var(--texto-fraco);
  }
  .revisao dd {
    margin: 0;
  }
  .botoes {
    display: flex;
    gap: 8px;
    justify-content: flex-end;
    margin-top: auto;
  }
  .erro {
    color: var(--perigo);
  }
</style>
