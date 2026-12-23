<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Fontes de dados: de onde vem cada informação, quando foi atualizada pela
  última vez, o último erro e quando será o próximo ciclo (seção 19).
-->
<script lang="ts">
  import { onMount } from 'svelte';

  import { api } from '../api';
  import Botao from '../components/Botao.svelte';
  import Icone from '../components/Icone.svelte';
  import { emQuanto, idade } from '../formato';
  import { navegacao } from '../navegacao.svelte';
  import { relogio } from '../relogio.svelte';
  import { tempoReal } from '../tempoReal.svelte';
  import type { Fonte } from '../tipos';

  let iniciais = $state<Fonte[]>([]);
  let erro = $state('');

  // A lista inicial vem da API; as mudanças chegam ao vivo por sistema.fontes.<id>.
  const fontes = $derived(
    iniciais.map((f) => (tempoReal.ultimo<Fonte>(`sistema.fontes.${f.id}`)?.dados ?? f)),
  );

  const rotulos = { aguardando: 'Aguardando', ok: 'Funcionando', erro: 'Com erro' } as const;

  onMount(async () => {
    try {
      iniciais = await api.fontes();
    } catch (e) {
      erro = e instanceof Error ? e.message : String(e);
    }
  });
</script>

<main class="fontes">
  <header>
    <Botao onclick={() => history.back()} aria-label="Voltar">
      <Icone nome="voltar" tamanho={20} />
    </Botao>
    <div>
      <h1>Fontes de dados</h1>
      <p>De onde vem cada informação da estação e se ela está em dia.</p>
    </div>
  </header>

  {#if erro}
    <p class="aviso">Não foi possível ler as fontes: {erro}</p>
  {:else if fontes.length === 0}
    <p class="aviso">Carregando…</p>
  {:else}
    <table>
      <thead>
        <tr>
          <th>Fonte</th>
          <th>Estado</th>
          <th>Última atualização</th>
          <th>Próximo ciclo</th>
          <th>Último erro</th>
        </tr>
      </thead>
      <tbody>
        {#each fontes as fonte (fonte.id)}
          <tr>
            <td>
              <strong>{fonte.nome}</strong>
              <small>{fonte.descricao}</small>
              {#if fonte.endereco}<small class="mono">{fonte.endereco}</small>{/if}
            </td>
            <td>
              <span class="estado {fonte.estado}">
                <span class="ponto" aria-hidden="true"></span>{rotulos[fonte.estado]}
              </span>
              {#if fonte.falhas_seguidas > 1}
                <small>{fonte.falhas_seguidas} falhas seguidas</small>
              {/if}
            </td>
            <td class="mono">
              {fonte.ultima_atualizacao
                ? idade(new Date(fonte.ultima_atualizacao), relogio.agora)
                : '—'}
            </td>
            <td class="mono">
              {fonte.proxima_atualizacao
                ? emQuanto(new Date(fonte.proxima_atualizacao), relogio.agora)
                : '—'}
            </td>
            <td>
              {#if fonte.ultimo_erro}
                {fonte.ultimo_erro}
                <small class="mono">
                  {idade(new Date(fonte.ultimo_erro_em ?? ''), relogio.agora)}
                </small>
              {:else}
                <span class="fraco">Nenhum</span>
              {/if}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
    <p class="nota">
      Cada módulo novo (propagação, DX, redes digitais…) acrescenta aqui as fontes que usa.
      <button class="link" onclick={() => navegacao.ir('configuracoes')}>Configurações</button>
    </p>
  {/if}
</main>

<style>
  .fontes {
    flex: 1;
    min-height: 0;
    overflow: auto;
    padding: var(--espaco) 20px;
  }
  header {
    display: flex;
    align-items: center;
    gap: 16px;
    margin-bottom: 16px;
  }
  h1 {
    margin: 0;
    font-size: 24px;
  }
  header p {
    margin: 2px 0 0;
    color: var(--texto-suave);
  }
  table {
    width: 100%;
    border-collapse: separate;
    border-spacing: 0;
    border: 1px solid var(--borda);
    border-radius: var(--raio);
    background: var(--fundo-cartao);
    overflow: hidden;
  }
  th,
  td {
    padding: 12px 14px;
    text-align: left;
    vertical-align: top;
    border-bottom: 1px solid var(--borda);
  }
  tbody tr:last-child td {
    border-bottom: 0;
  }
  th {
    font-size: 12px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--texto-fraco);
    background: var(--fundo-elevado);
  }
  small {
    display: block;
    margin-top: 2px;
    font-size: 12px;
    color: var(--texto-fraco);
  }
  .estado {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-weight: 600;
  }
  .ponto {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--texto-fraco);
  }
  .ok .ponto {
    background: var(--ok);
  }
  .erro {
    color: var(--perigo);
  }
  .erro .ponto {
    background: var(--perigo);
  }
  .aguardando {
    color: var(--texto-suave);
  }
  .fraco,
  .aviso,
  .nota {
    color: var(--texto-fraco);
  }
  .nota {
    font-size: 13px;
  }
  .link {
    min-height: 32px;
    padding: 0 4px;
    border: 0;
    background: none;
    color: var(--destaque);
    font: inherit;
    text-decoration: underline;
    cursor: pointer;
  }
</style>
