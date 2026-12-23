<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Acesso (seção 16.2): entrar, sair e, para o administrador, os usuários.
  Perfis: visitante (vê os painéis), operador (vê também a auditoria) e
  administrador (configura e libera a transmissão). O primeiro administrador
  só pode ser criado na própria estação; o login só vale da rede local.
-->
<script lang="ts">
  import { acesso } from '../acesso.svelte';
  import { api } from '../api';
  import { avisos } from '../avisos.svelte';
  import Botao from '../components/Botao.svelte';
  import type { UsuarioEstacao } from '../tipos';

  const SENHA_MINIMA = 10;

  let nome = $state('');
  let senha = $state('');
  let repetir = $state('');
  let ocupado = $state(false);
  let erro = $state('');

  let usuarios = $state<UsuarioEstacao[]>([]);
  let novoNome = $state('');
  let novaSenha = $state('');
  let novoPerfil = $state<'operador' | 'administrador'>('operador');

  const estado = $derived(acesso.estado);
  const criando = $derived(estado && !estado.existe_administrador);
  const admin = $derived(acesso.pode('administrador'));

  async function carregarUsuarios() {
    if (!acesso.pode('administrador')) return;
    try {
      usuarios = await api.usuarios();
    } catch (e) {
      avisos.mostrar((e as Error).message, 'erro');
    }
  }

  $effect(() => {
    if (admin) void carregarUsuarios();
  });

  async function enviar(evento: SubmitEvent) {
    evento.preventDefault();
    erro = '';
    if (criando && senha !== repetir) {
      erro = 'As senhas não conferem.';
      return;
    }
    ocupado = true;
    try {
      if (criando) await acesso.criarAdministrador(nome.trim(), senha);
      else await acesso.entrar(nome.trim(), senha);
      senha = repetir = '';
    } catch (e) {
      erro = (e as Error).message;
    } finally {
      ocupado = false;
    }
  }

  async function criarUsuario(evento: SubmitEvent) {
    evento.preventDefault();
    ocupado = true;
    try {
      await api.criarUsuario(novoNome.trim(), novaSenha, novoPerfil);
      avisos.mostrar(`Usuário ${novoNome.trim()} criado.`, 'ok');
      novoNome = novaSenha = '';
      await carregarUsuarios();
    } catch (e) {
      avisos.mostrar((e as Error).message, 'erro', 7000);
    } finally {
      ocupado = false;
    }
  }

  async function desativar(u: UsuarioEstacao) {
    try {
      await api.desativarUsuario(u.nome);
      avisos.mostrar(`Usuário ${u.nome} desativado.`, 'ok');
      await carregarUsuarios();
    } catch (e) {
      avisos.mostrar((e as Error).message, 'erro', 7000);
    }
  }
</script>

<div class="acesso">
  <section class="cartao principal">
    {#if !estado}
      <p class="fraco">{acesso.erro ?? 'Verificando…'}</p>
    {:else if estado.usuario}
      <h2>Conectado</h2>
      <p class="quem" data-testid="acesso-usuario">
        <strong>{estado.usuario}</strong> <span class="perfil">{estado.perfil}</span>
      </p>
      <p class="fraco">A sessão termina sozinha depois de 2 horas sem uso ou 12 horas no total.</p>
      <Botao onclick={() => acesso.sair()} data-testid="acesso-sair">Sair</Botao>
    {:else if criando && !estado.nesta_estacao}
      <h2>Ainda não há administrador</h2>
      <p>
        Por segurança, o primeiro administrador só pode ser criado na tela da própria estação (o
        Raspberry Pi), não por outro computador da rede.
      </p>
    {:else if !criando && !estado.rede_local}
      <h2>Fora da rede local</h2>
      <p>O login só é aceito de computadores da rede local da estação.</p>
    {:else}
      <h2>{criando ? 'Criar o administrador' : 'Entrar'}</h2>
      {#if criando}
        <p class="fraco">
          O administrador configura e libera a transmissão do hotspot. Use uma senha com pelo menos
          {SENHA_MINIMA} caracteres.
        </p>
      {/if}
      <form onsubmit={enviar} data-testid="acesso-formulario">
        <label>
          Usuário
          <input bind:value={nome} autocomplete="username" required maxlength="40" data-testid="acesso-nome" />
        </label>
        <label>
          Senha
          <input
            type="password"
            bind:value={senha}
            autocomplete={criando ? 'new-password' : 'current-password'}
            required
            data-testid="acesso-senha"
          />
        </label>
        {#if criando}
          <label>
            Repita a senha
            <input
              type="password"
              bind:value={repetir}
              autocomplete="new-password"
              required
              data-testid="acesso-repetir"
            />
          </label>
        {/if}
        {#if erro}<p class="erro" data-testid="acesso-erro">{erro}</p>{/if}
        <Botao variante="primario" type="submit" disabled={ocupado} data-testid="acesso-entrar">
          {criando ? 'Criar e entrar' : 'Entrar'}
        </Botao>
      </form>
    {/if}
  </section>

  <section class="cartao lateral">
    {#if admin}
      <h2>Usuários</h2>
      <ul class="usuarios" data-testid="acesso-usuarios">
        {#each usuarios as u (u.nome)}
          <li class:inativo={!u.ativo}>
            <strong>{u.nome}</strong>
            <span class="perfil">{u.perfil}</span>
            {#if !u.ativo}
              <small>desativado</small>
            {:else if u.nome !== estado?.usuario}
              <button class="link" onclick={() => desativar(u)}>Desativar</button>
            {/if}
          </li>
        {/each}
      </ul>
      <form class="novo" onsubmit={criarUsuario}>
        <input bind:value={novoNome} placeholder="Novo usuário" maxlength="40" required autocomplete="off" />
        <input
          type="password"
          bind:value={novaSenha}
          placeholder="Senha ({SENHA_MINIMA}+)"
          required
          autocomplete="new-password"
        />
        <select bind:value={novoPerfil} aria-label="Perfil">
          <option value="operador">operador</option>
          <option value="administrador">administrador</option>
        </select>
        <Botao type="submit" disabled={ocupado}>Criar</Botao>
      </form>
    {:else}
      <h2>Perfis</h2>
      <dl class="perfis">
        <dt>Visitante</dt>
        <dd>Vê os painéis, sem entrar. Pode usar a parada rápida na tela da estação.</dd>
        <dt>Operador</dt>
        <dd>Vê também o registro de auditoria.</dd>
        <dt>Administrador</dt>
        <dd>Configura e libera a transmissão do hotspot e cuida dos usuários.</dd>
      </dl>
    {/if}
  </section>
</div>

<style>
  .acesso {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: var(--espaco);
    padding: 8px var(--espaco) var(--espaco);
  }
  .cartao {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-height: 0;
    overflow-y: auto;
    padding: 12px 16px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: linear-gradient(180deg, var(--fundo-cartao), var(--fundo-elevado));
  }
  .cartao :global(.botao) {
    align-self: flex-start;
  }
  h2 {
    margin: 0;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--texto-suave);
  }
  p {
    margin: 0;
    line-height: 1.45;
  }
  .fraco {
    font-size: 13px;
    color: var(--texto-fraco);
  }
  .quem strong {
    font-size: 24px;
  }
  .perfil {
    margin-left: 6px;
    padding: 2px 8px;
    border-radius: 999px;
    border: 1px solid var(--borda);
    font-size: 12px;
    color: var(--texto-suave);
  }
  form {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  label {
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-size: 12px;
    color: var(--texto-suave);
  }
  input,
  select {
    min-height: var(--toque);
    min-width: 0;
    padding: 0 12px;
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
  .erro {
    color: var(--perigo);
    font-size: 14px;
  }
  .usuarios {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .usuarios li {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: var(--toque);
    border-top: 1px solid var(--borda);
  }
  .usuarios .inativo {
    color: var(--texto-fraco);
  }
  .usuarios small,
  .usuarios .link {
    margin-left: auto;
  }
  .link {
    min-height: 40px;
    padding: 0 10px;
    border: 0;
    background: none;
    color: var(--perigo);
    font: inherit;
    font-size: 14px;
    font-weight: 600;
    cursor: pointer;
  }
  .novo {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
  }
  .perfis {
    margin: 0;
    font-size: 14px;
  }
  .perfis dt {
    margin-top: 8px;
    font-weight: 700;
  }
  .perfis dd {
    margin: 2px 0 0;
    color: var(--texto-suave);
  }
</style>
