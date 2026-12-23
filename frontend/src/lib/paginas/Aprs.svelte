<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  APRS (Fase 5, entrega 5f): estações, objetos e itens APRS no raio escolhido
  em volta da estação, pelo APRS-IS. Aba Lista (mais recentes primeiro) e
  aba Mapa (local, com anéis de distância). Só recepção: nada é transmitido.
-->
<script lang="ts" module>
  // A aba escolhida continua valendo ao sair e voltar para a página.
  let aba = $state<'lista' | 'mapa'>('lista');
</script>

<script lang="ts">
  import { onMount } from 'svelte';

  import { api } from '../api';
  import { distancia, raioMapa, simbolo } from '../aprs';
  import Botao from '../components/Botao.svelte';
  import { pontoCardeal } from '../geo';
  import MapaAprs from './MapaAprs.svelte';
  import { tempoReal } from '../tempoReal.svelte';
  import type { Estacao, EstacaoAprs, EstacoesAprs, PreferenciasAprs } from '../tipos';

  let { estacao }: { estacao: Estacao | null } = $props();

  const RAIOS = [25, 50, 100, 200, 300, 500];
  const JANELAS = [30, 60, 120, 240];

  const fuso = $derived(estacao?.fuso_horario ?? 'America/Sao_Paulo');
  const dados = $derived(tempoReal.ultimo<EstacoesAprs>('aprs.estacoes')?.dados);
  const lista = $derived(dados?.estacoes ?? []);

  let escolhida = $state<string | null>(null);
  const atual = $derived<EstacaoAprs | null>(
    lista.find((e) => e.chave === escolhida) ?? lista[0] ?? null,
  );

  let ajustando = $state(false);
  let preferencias = $state<PreferenciasAprs | null>(null);
  let erro = $state('');
  let salvando = $state(false);

  const hora = $derived(
    new Intl.DateTimeFormat('pt-BR', { timeZone: fuso, hour: '2-digit', minute: '2-digit' }),
  );
  const num = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });

  onMount(() => {
    api
      .preferenciasAprs()
      .then((p) => (preferencias = p))
      .catch((e: Error) => (erro = e.message));
  });

  async function salvar(p: PreferenciasAprs) {
    salvando = true;
    try {
      preferencias = await api.salvarPreferenciasAprs(p);
      erro = '';
    } catch (e) {
      erro = (e as Error).message;
    } finally {
      salvando = false;
    }
  }

  const estado = $derived(
    !dados
      ? 'conectando'
      : dados.conectado
        ? 'ao vivo'
        : dados.erro
          ? 'reconectando'
          : 'conectando',
  );

  function tipoTexto(e: EstacaoAprs): string {
    const nome = simbolo(e.tabela, e.simbolo, e.comentario).nome;
    return e.tipo === 'objeto' ? `Objeto · ${nome}` : e.tipo === 'item' ? `Item · ${nome}` : nome;
  }

  function escolher(chave: string) {
    escolhida = chave;
  }
</script>

<div class="aprs-pagina">
  {#if !estacao?.grid_locator}
    <section class="cartao vazio" data-testid="aprs-sem-grid">
      <h2>Informe o grid locator da estação</h2>
      <p>O APRS mostra as estações em volta do seu local. Cadastre o grid locator em Configurações.</p>
    </section>
  {:else}
    <div class="barra">
      <span class="rede" class:on={dados?.conectado} data-testid="aprs-estado">
        <i></i>APRS-IS <small>{estado}</small>
      </span>
      <div class="abas" role="tablist" aria-label="Visão do APRS">
        <button role="tab" aria-selected={aba === 'lista'} onclick={() => (aba = 'lista')}>
          Lista
        </button>
        <button role="tab" aria-selected={aba === 'mapa'} onclick={() => (aba = 'mapa')}>Mapa</button>
      </div>
      <small class="resumo" data-testid="aprs-resumo">
        {#if dados}
          {lista.length} no raio de {dados.raio_km} km · últimos {dados.janela_min} min
        {/if}
      </small>
      <Botao onclick={() => (ajustando = !ajustando)} aria-expanded={ajustando}>
        {ajustando ? 'Fechar ajustes' : 'Ajustes'}
      </Botao>
    </div>

    <section class="cartao principal" aria-label="Estações APRS">
      {#if !lista.length}
        <p class="nada" data-testid="aprs-vazio">
          {dados?.conectado
            ? 'Nenhuma estação APRS no raio desde que a estação conectou.'
            : dados?.erro
              ? `Sem conexão com o APRS-IS: ${dados.erro}`
              : 'Conectando ao APRS-IS…'}
        </p>
      {:else if aba === 'mapa' && dados?.local}
        <MapaAprs
          local={dados.local}
          raioKm={raioMapa(
            dados.raio_km,
            lista.map((e) => e.distancia_km),
          )}
          estacoes={lista}
          escolhida={atual?.chave ?? null}
          aoEscolher={escolher}
        />
      {:else}
        <div class="rolagem">
          <table>
            <thead>
              <tr>
                <th>Hora</th>
                <th>Indicativo</th>
                <th>Tipo</th>
                <th class="num">Distância</th>
                <th class="num">Velocidade</th>
              </tr>
            </thead>
            <tbody>
              {#each lista as e (e.chave)}
                <tr
                  class:escolhida={e.chave === atual?.chave}
                  onclick={() => escolher(e.chave)}
                  data-testid="aprs-estacao"
                >
                  <td class="mono">{hora.format(new Date(e.hora))}</td>
                  <td><strong class="indicativo">{e.chave}</strong></td>
                  <td class="tipo"><i class="cor {simbolo(e.tabela, e.simbolo, e.comentario).categoria}"></i>{tipoTexto(e)}</td>
                  <td class="num mono">{distancia(e.distancia_km, e.rumo_graus)}</td>
                  <td class="num mono">
                    {e.velocidade_kmh && e.velocidade_kmh > 3 ? `${Math.round(e.velocidade_kmh)} km/h` : '—'}
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/if}
    </section>

    <aside class="lado">
      {#if ajustando}
        <section class="cartao ajustes" aria-label="Ajustes do APRS">
          <h2>O que mostrar</h2>
          {#if preferencias}
            {@const p = preferencias}
            <span class="rotulo">Raio em volta da estação</span>
            <div class="opcoes">
              {#each RAIOS as r (r)}
                <button
                  class="opcao"
                  aria-pressed={p.raio_km === r}
                  disabled={salvando}
                  onclick={() => salvar({ ...p, raio_km: r })}>{r} km</button
                >
              {/each}
            </div>
            <span class="rotulo">Manter quem transmitiu nos últimos</span>
            <div class="opcoes">
              {#each JANELAS as j (j)}
                <button
                  class="opcao"
                  aria-pressed={p.janela_min === j}
                  disabled={salvando}
                  onclick={() => salvar({ ...p, janela_min: j })}
                  >{j < 60 ? `${j} min` : `${j / 60} h`}</button
                >
              {/each}
            </div>
            <span class="rotulo">Objetos e itens (repetidoras, eventos)</span>
            <div class="opcoes">
              <button
                class="opcao"
                aria-pressed={p.objetos}
                disabled={salvando}
                onclick={() => salvar({ ...p, objetos: true })}>Mostrar</button
              >
              <button
                class="opcao"
                aria-pressed={!p.objetos}
                disabled={salvando}
                onclick={() => salvar({ ...p, objetos: false })}>Esconder</button
              >
            </div>
            <small>Ao mudar o raio, a estação refaz a conexão com o filtro novo.</small>
          {/if}
          {#if erro}<p class="erro" role="alert">{erro}</p>{/if}
        </section>
      {:else if atual}
        <section class="cartao detalhe" aria-label="Estação escolhida" data-testid="aprs-detalhe">
          <h2>{tipoTexto(atual)}</h2>
          <strong class="grande indicativo">{atual.chave}</strong>
          {#if atual.tipo !== 'estacao'}<small>de <span class="indicativo">{atual.origem}</span></small>{/if}
          <dl>
            <dt>Distância</dt>
            <dd>{distancia(atual.distancia_km, atual.rumo_graus)}</dd>
            <dt>Ouvida</dt>
            <dd>{hora.format(new Date(atual.hora))} · {atual.pacotes} pacote{atual.pacotes > 1 ? 's' : ''}</dd>
            {#if atual.velocidade_kmh && atual.velocidade_kmh > 3}
              <dt>Movimento</dt>
              <dd>
                {Math.round(atual.velocidade_kmh)} km/h{atual.rumo != null
                  ? ` para ${pontoCardeal(atual.rumo)} (${atual.rumo}°)`
                  : ''}
              </dd>
            {/if}
            {#if atual.altitude_m != null}
              <dt>Altitude</dt>
              <dd>{num.format(atual.altitude_m)} m</dd>
            {/if}
            {#if atual.clima}
              {@const c = atual.clima}
              <dt>Tempo</dt>
              <dd data-testid="aprs-clima">
                {[
                  c.temperatura_c != null ? `${num.format(c.temperatura_c)} °C` : '',
                  c.umidade_pct != null ? `${c.umidade_pct}%` : '',
                  c.pressao_hpa != null ? `${num.format(c.pressao_hpa)} hPa` : '',
                  c.vento_kmh != null ? `vento ${Math.round(c.vento_kmh)} km/h` : '',
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </dd>
            {/if}
            <dt>Via</dt>
            <dd>{atual.via === 'internet' ? 'internet' : `igate ${atual.via}`}</dd>
          </dl>
          {#if atual.comentario}<p class="comentario nome">{atual.comentario}</p>{/if}
        </section>
      {:else}
        <section class="cartao detalhe">
          <h2>Estação escolhida</h2>
          <p class="nada">Toque numa estação para ver os detalhes.</p>
        </section>
      {/if}
    </aside>

    <p class="credito" data-testid="aprs-credito">
      {dados?.credito ?? 'APRS-IS (aprs2.net), rede aberta de radioamadores; só recepção'} · nada é
      transmitido
      {#if dados?.servidor}· servidor {dados.servidor}{/if}
    </p>
  {/if}
</div>

<style>
  .aprs-pagina {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: minmax(0, 1fr) 300px;
    grid-template-rows: auto minmax(0, 1fr) auto;
    gap: 8px var(--espaco);
    padding: 8px var(--espaco) 4px;
  }
  .barra {
    grid-column: 1 / -1;
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .rede {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-height: 44px;
    padding: 0 14px;
    border-radius: 999px;
    border: 1px solid var(--borda);
    font-weight: 700;
  }
  .rede i {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--ambar);
  }
  .rede.on i {
    background: var(--ok);
    box-shadow: 0 0 0 4px color-mix(in srgb, var(--ok) 25%, transparent);
  }
  .rede small {
    font-weight: 500;
  }
  .abas {
    display: flex;
    gap: 6px;
    padding: 3px;
    border-radius: 12px;
    border: 1px solid var(--borda);
    background: var(--fundo-elevado);
  }
  .abas button {
    min-width: 96px;
    min-height: 40px;
    border: 0;
    border-radius: 9px;
    background: none;
    color: var(--texto-suave);
    font: inherit;
    font-weight: 600;
    cursor: pointer;
  }
  .abas button[aria-selected='true'] {
    background: var(--fundo-cartao);
    color: var(--destaque);
    box-shadow: inset 0 0 0 1px var(--destaque);
  }
  .resumo {
    margin-right: auto;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .cartao {
    display: flex;
    flex-direction: column;
    min-height: 0;
    padding: 12px 14px 10px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: linear-gradient(180deg, var(--fundo-cartao), var(--fundo-elevado));
  }
  .vazio {
    grid-column: 1 / -1;
    grid-row: 1 / -1;
    justify-content: center;
    align-items: center;
    text-align: center;
  }
  .principal {
    padding: 8px 10px;
  }
  h2 {
    margin: 0 0 6px;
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
    padding: 0 6px;
    border-top: 1px solid var(--borda);
    font-size: 15px;
    white-space: nowrap;
  }
  tbody tr {
    cursor: pointer;
  }
  tr.escolhida td {
    background: color-mix(in srgb, var(--destaque) 10%, transparent);
  }
  .num {
    text-align: right;
  }
  .indicativo {
    font-weight: 700;
    letter-spacing: 0.02em;
  }
  .tipo {
    color: var(--texto-suave);
    font-size: 14px;
    max-width: 230px;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .cor {
    display: inline-block;
    width: 9px;
    height: 9px;
    margin-right: 8px;
    border-radius: 50%;
    background: #cbd5e1;
  }
  .cor.veiculo {
    background: var(--destaque);
  }
  .cor.fixa {
    background: #9fb3cc;
  }
  .cor.digi {
    background: #a78bfa;
  }
  .cor.clima {
    background: #60a5fa;
  }
  .cor.repetidora {
    background: var(--ok);
  }
  .cor.pessoa {
    background: #f472b6;
  }
  .cor.aereo,
  .cor.servico {
    background: var(--ambar);
  }
  .cor.nautico {
    background: #38bdf8;
  }
  .nada {
    margin: auto;
    max-width: 380px;
    text-align: center;
    color: var(--texto-suave);
  }
  .lado {
    display: flex;
    flex-direction: column;
    min-height: 0;
  }
  .lado .cartao {
    flex: 1;
  }
  .grande {
    font-size: 26px;
  }
  dl {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 6px 12px;
    margin: 12px 0 8px;
    font-size: 14px;
  }
  dt {
    color: var(--texto-fraco);
  }
  dd {
    margin: 0;
  }
  .comentario {
    margin: 4px 0 0;
    padding: 8px 10px;
    border-radius: 10px;
    background: var(--fundo);
    font-size: 13px;
    color: var(--texto-suave);
    overflow-wrap: anywhere;
  }
  .ajustes {
    gap: 6px;
  }
  .rotulo {
    font-size: 12px;
    color: var(--texto-suave);
    margin-top: 4px;
  }
  .opcoes {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .opcao {
    min-height: 44px;
    min-width: 72px;
    padding: 0 10px;
    border-radius: 10px;
    border: 1px solid var(--borda);
    background: var(--fundo-elevado);
    color: var(--texto);
    font: inherit;
    font-size: 14px;
    cursor: pointer;
  }
  .opcao[aria-pressed='true'] {
    border-color: var(--destaque);
    color: var(--destaque);
    box-shadow: inset 0 0 0 1px var(--destaque);
  }
  .erro {
    margin: 0;
    color: var(--perigo);
    font-size: 13px;
  }
  .credito {
    grid-column: 1 / -1;
    margin: 0;
    font-size: 12px;
    color: var(--texto-fraco);
  }
</style>
