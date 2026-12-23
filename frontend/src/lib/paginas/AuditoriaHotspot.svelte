<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Auditoria (seção 16.3): tudo o que foi feito ou recusado no hotspot, do
  mais recente para o mais antigo. O registro é só de acréscimo (o banco não
  deixa apagar nem alterar) e não pode ser desligado. Operador ou acima.
-->
<script lang="ts">
  import { acesso } from '../acesso.svelte';
  import { api } from '../api';
  import Botao from '../components/Botao.svelte';
  import { resumoDetalhes, rotuloAcao, rotuloResultado } from '../hotspot';
  import type { Estacao, ItemAuditoria } from '../tipos';

  let { estacao, irAcesso }: { estacao: Estacao | null; irAcesso: () => void } = $props();

  let itens = $state<ItemAuditoria[]>([]);
  let erro = $state('');
  let carregando = $state(false);

  const pode = $derived(acesso.pode('operador'));
  const fuso = $derived(estacao?.fuso_horario ?? 'America/Sao_Paulo');
  const data = $derived(
    new Intl.DateTimeFormat('pt-BR', {
      timeZone: fuso,
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }),
  );

  async function carregar() {
    carregando = true;
    try {
      itens = await api.auditoria(300);
      erro = '';
    } catch (e) {
      erro = (e as Error).message;
    } finally {
      carregando = false;
    }
  }

  $effect(() => {
    if (pode) void carregar();
  });
</script>

<div class="auditoria">
  {#if !pode}
    <section class="cartao aviso" data-testid="auditoria-precisa-login">
      <p>O registro de auditoria é visto por operadores e administradores.</p>
      <Botao variante="primario" onclick={irAcesso}>Entrar</Botao>
    </section>
  {:else}
    <section class="cartao">
      <header>
        <h2>Registro de auditoria</h2>
        <small>horários em {fuso}; guardados em UTC · não pode ser apagado nem desligado</small>
        <Botao onclick={carregar} disabled={carregando}>Atualizar</Botao>
      </header>
      {#if erro}<p class="erro">{erro}</p>{/if}
      <div class="rolagem">
        <table>
          <thead>
            <tr>
              <th>Quando</th>
              <th>Ação</th>
              <th>Resultado</th>
              <th>Quem</th>
              <th>Detalhes</th>
            </tr>
          </thead>
          <tbody>
            {#each itens as a (a.id)}
              <tr data-testid="auditoria-item">
                <td class="mono">{data.format(new Date(a.criado_em))}</td>
                <td>{rotuloAcao(a.acao)}</td>
                <td><span class="resultado {a.resultado}">{rotuloResultado(a.resultado)}</span></td>
                <td>
                  {a.usuario ?? 'na tela da estação'}
                  <small class="mono">{a.origem ?? ''}</small>
                </td>
                <td class="detalhes">
                  {#if a.motivo}<span class="motivo">{a.motivo}</span>{/if}
                  <small>{resumoDetalhes(a.detalhes)}</small>
                </td>
              </tr>
            {:else}
              <tr><td colspan="5" class="vazio">Nada registrado ainda.</td></tr>
            {/each}
          </tbody>
        </table>
      </div>
    </section>
  {/if}
</div>

<style>
  .auditoria {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    padding: 8px var(--espaco) var(--espaco);
  }
  .cartao {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 6px;
    min-height: 0;
    padding: 10px 14px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: linear-gradient(180deg, var(--fundo-cartao), var(--fundo-elevado));
  }
  .aviso {
    flex: 0;
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
  }
  .aviso p {
    margin: 0;
  }
  header {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  h2 {
    margin: 0;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--texto-suave);
  }
  header small {
    margin-right: auto;
  }
  small {
    font-size: 12px;
    color: var(--texto-fraco);
  }
  .rolagem {
    flex: 1;
    min-height: 0;
    overflow-y: auto;
  }
  table {
    width: 100%;
    border-collapse: collapse;
  }
  th {
    position: sticky;
    top: 0;
    background: var(--fundo-cartao);
    text-align: left;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--texto-fraco);
    padding: 0 6px 4px;
  }
  td {
    height: 44px;
    padding: 2px 6px;
    border-top: 1px solid var(--borda);
    font-size: 14px;
    vertical-align: middle;
  }
  td.mono {
    white-space: nowrap;
  }
  td small {
    display: block;
  }
  .detalhes {
    max-width: 380px;
  }
  .motivo {
    display: block;
    color: var(--texto-suave);
  }
  .resultado {
    padding: 1px 8px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
  }
  .resultado.ok {
    color: var(--ok);
    background: color-mix(in srgb, var(--ok) 16%, transparent);
  }
  .resultado.recusado {
    color: var(--ambar);
    background: color-mix(in srgb, var(--ambar) 16%, transparent);
  }
  .resultado.erro {
    color: var(--perigo);
    background: color-mix(in srgb, var(--perigo) 16%, transparent);
  }
  .vazio {
    text-align: center;
    color: var(--texto-suave);
  }
  .erro {
    color: var(--perigo);
  }
</style>
