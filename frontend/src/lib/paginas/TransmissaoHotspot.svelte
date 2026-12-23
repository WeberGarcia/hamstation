<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Transmissão do hotspot (seção 16.1; Fase 6, entregas 6b e 6c).

  O TX começa bloqueado. Só o administrador, da rede local, libera: confere a
  tabela de canais, informa indicativo e classe, escolhe um canal do plano da
  Anatel (simplex IVG ou duplex repetidora, ADR 0007), confirma que é o
  responsável e, depois de ver o que vai mudar, segura o botão para
  confirmar. No duplex, o quadro de regras de repetidora mostra o que falta no
  arquivo do MMDVMHost (Ato 3448/2026, item 10.5). Nada transmite sozinho: o MMDVMHost só é iniciado aqui, a pedido.
  Tudo (inclusive as recusas) vai para a auditoria no servidor.
-->
<script lang="ts">
  import { onMount } from 'svelte';

  import { acesso } from '../acesso.svelte';
  import { api } from '../api';
  import { avisos } from '../avisos.svelte';
  import Botao from '../components/Botao.svelte';
  import Dialogo from '../components/Dialogo.svelte';
  import {
    acharCanal,
    chaveCanal,
    estadoServico,
    faixasDoModo,
    intervalo,
    linhasDoPlano,
    NOME_MODO,
    planosDe,
    rotuloCampo,
    rotuloCanal,
    valorCampo,
    type Modo,
  } from '../hotspot';
  import { mhz } from '../mmdvm';
  import { tempoReal } from '../tempoReal.svelte';
  import type {
    Estacao,
    EstadoTransmissao,
    ImportacaoMmdvm,
    PreparacaoTx,
    RegrasRepetidora,
    ServicosHotspot,
  } from '../tipos';

  let { irAcesso, estacao = null }: { irAcesso: () => void; estacao?: Estacao | null } = $props();

  let estado = $state<EstadoTransmissao | null>(null);
  let servicosApi = $state<ServicosHotspot | null>(null);
  let erro = $state('');
  let ocupado = $state(false);

  // Formulário
  let indicativo = $state('');
  let classe = $state<'A' | 'B' | 'C' | ''>('');
  let modo = $state<Modo>('simplex');
  let faixa = $state('');
  let chave = $state('');
  /** Frequências lidas do MMDVMHost que não são canal do plano. */
  let foraDoPlano = $state<{ rx: number; tx: number } | null>(null);
  let regras = $state<RegrasRepetidora | null>(null);
  let responsavel = $state(false);
  let preparado = $state<PreparacaoTx | null>(null);
  let importado = $state<ImportacaoMmdvm | null>(null);
  let dialogo = $state<'validar' | 'confirmar' | 'iniciar' | 'bloquear' | null>(null);

  const doTopico = $derived(tempoReal.ultimo<ServicosHotspot>('mmdvm.servicos')?.dados);
  const servicos = $derived(doTopico ?? servicosApi);
  const admin = $derived(acesso.pode('administrador'));
  const rodando = $derived(
    doTopico?.hotspot_rodando ??
      servicos?.servicos.some((s) => s.nome === 'mmdvmhost' && s.ativo) ??
      false,
  );
  const config = $derived(estado?.configuracao ?? null);
  const validacao = $derived(estado?.faixas.validacao ?? null);
  const canais = $derived(estado?.faixas.canais ?? []);
  const faixasModo = $derived(faixasDoModo(canais, modo));
  const planos = $derived(planosDe(canais, modo, faixa));
  const canal = $derived(canais.find((c) => chaveCanal(c) === chave) ?? null);
  const linhas = $derived(linhasDoPlano(canais));
  const formularioOk = $derived(
    indicativo.trim().length >= 3 && classe !== '' && canal !== null && responsavel,
  );

  const data = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
  const quando = (iso: string | undefined | null) => (iso ? data.format(new Date(iso)) : '—');

  async function carregar() {
    try {
      estado = await api.transmissao();
      erro = '';
      if (estado.configuracao && !indicativo) preencher(estado.configuracao);
    } catch (e) {
      erro = (e as Error).message;
    }
  }

  function escolherModo(m: Modo) {
    modo = m;
    const lista = faixasDoModo(canais, m);
    if (!lista.includes(faixa)) faixa = lista[lista.length - 1] ?? '';
    if (canal?.modo !== m) chave = '';
  }

  function escolherFaixa(f: string) {
    faixa = f;
    if (canal?.faixa !== f) chave = '';
  }

  function preencher(c: { indicativo?: string | null; classe?: string; rx_hz?: number | null; tx_hz?: number | null }) {
    if (c.indicativo) indicativo = c.indicativo;
    if (c.classe === 'A' || c.classe === 'B' || c.classe === 'C') classe = c.classe;
    if (!c.rx_hz || !c.tx_hz) return;
    const achado = acharCanal(canais, c.rx_hz, c.tx_hz);
    if (achado) {
      modo = achado.modo;
      faixa = achado.faixa;
      chave = chaveCanal(achado);
      foraDoPlano = null;
    } else {
      foraDoPlano = { rx: c.rx_hz, tx: c.tx_hz };
      escolherModo(c.rx_hz === c.tx_hz ? 'simplex' : 'duplex');
      chave = '';
    }
  }

  async function carregarRegras() {
    try {
      regras = await api.repetidora();
    } catch {
      regras = null;
    }
  }

  onMount(async () => {
    await carregar();
    // Sem liberação anterior, indicativo e classe vêm do cadastro da estação (R14).
    if (!estado?.configuracao && estacao) {
      preencher({ indicativo: estacao.indicativo, classe: estacao.classe_licenca ?? undefined });
    }
    if (!faixa) escolherModo(modo);
    void carregarRegras();
    try {
      servicosApi = await api.servicosHotspot();
    } catch {
      /* o tópico mmdvm.servicos traz o mesmo */
    }
  });

  async function acao(fn: () => Promise<unknown>, ok?: string) {
    ocupado = true;
    try {
      await fn();
      if (ok) avisos.mostrar(ok, 'ok', 5000);
      return true;
    } catch (e) {
      avisos.mostrar((e as Error).message, 'erro', 8000);
      void acesso.carregar();
      return false;
    } finally {
      ocupado = false;
      dialogo = null;
      await carregar();
    }
  }

  async function importar() {
    await acao(async () => {
      const dados = await api.importarMmdvm();
      preencher(dados);
      importado = dados;
      void carregarRegras();
      avisos.mostrar('Preenchido com a configuração do hotspot. Confira antes de liberar.', 'info', 6000);
    });
  }

  async function conferir() {
    if (!formularioOk || canal === null || classe === '') return;
    ocupado = true;
    try {
      preparado = await api.prepararTx({
        indicativo: indicativo.trim().toUpperCase(),
        classe,
        rx_hz: canal.rx_hz,
        tx_hz: canal.tx_hz,
        responsavel,
      });
      dialogo = 'confirmar';
    } catch (e) {
      avisos.mostrar((e as Error).message, 'erro', 9000);
    } finally {
      ocupado = false;
    }
  }

  async function confirmar() {
    const codigo = preparado?.codigo;
    preparado = null;
    if (codigo) await acao(() => api.confirmarTx(codigo), 'TX do hotspot liberado.');
    responsavel = false;
  }
</script>

<div class="transmissao">
  <section class="cartao situacao" aria-label="Situação da transmissão">
    <div class="tx" class:liberado={estado?.liberado} data-testid="tx-situacao">
      <span class="rotulo">TX do hotspot</span>
      <strong>{estado ? (estado.liberado ? 'Liberado' : 'Bloqueado') : '…'}</strong>
      {#if estado && !estado.liberado && estado.motivo}
        <small data-testid="tx-motivo">{estado.motivo}</small>
      {/if}
    </div>

    {#if doTopico?.divergencia}
      <p class="perigo" data-testid="tx-divergencia">
        O MMDVMHost está no ar com {doTopico.divergencia}. Use a parada rápida e acerte a
        configuração.
      </p>
    {/if}

    {#if estado?.liberado && config}
      <dl class="config">
        <dt>Indicativo</dt><dd>{config.indicativo} · classe {config.classe}</dd>
        <dt>RX / TX</dt><dd class="mono">{mhz(config.rx_hz)} / {mhz(config.tx_hz)} MHz</dd>
        {#if acharCanal(canais, config.rx_hz, config.tx_hz)}
          <dt>Canal</dt><dd>{acharCanal(canais, config.rx_hz, config.tx_hz)?.nome}</dd>
        {/if}
        <dt>Liberado por</dt><dd>{config.responsavel} em {quando(config.confirmado_em)}</dd>
      </dl>
    {/if}

    <h3>Serviços</h3>
    {#if servicos?.disponivel}
      <ul class="servicos" data-testid="hotspot-servicos">
        {#each servicos.servicos as s (s.nome)}
          <li class:ativo={s.ativo} class:falha={s.estado === 'failed'}>
            <i aria-hidden="true"></i>
            <span class="mono">{s.nome}</span>
            <small>{estadoServico(s.estado)}</small>
          </li>
        {/each}
      </ul>
    {:else}
      <p class="fraco" data-testid="hotspot-servicos-indisponivel">
        {servicos?.motivo ?? 'Verificando os serviços…'}
      </p>
    {/if}

    <h3>
      Regras de repetidora
      {#if regras?.aplica && regras.faltando}
        <span class="faltando" data-testid="regras-faltando">· {regras.faltando} faltando</span>
      {/if}
    </h3>
    {#if regras?.aplica}
      <ul class="regras" data-testid="regras-repetidora">
        {#each regras.regras as r (r.regra)}
          <li class={r.situacao} title={r.referencia}>
            <i aria-hidden="true"></i>
            <div>
              <span>{r.regra}</span>
              <small>{r.detalhe}</small>
            </div>
          </li>
        {/each}
      </ul>
      <p class="nota">
        Hotspot duplex é estação repetidora (Ato 3448/2026, item 10.5). O HamStation Hub só lê o
        arquivo do MMDVMHost: acerte o que faltar no Pi-Star ou no WPSD.
      </p>
    {:else}
      <p class="fraco" data-testid="regras-nao-aplica">{regras?.motivo ?? 'Verificando…'}</p>
    {/if}

    <div class="botoes">
      {#if admin && estado?.liberado && !rodando && servicos?.disponivel}
        <Botao variante="primario" disabled={ocupado} onclick={() => (dialogo = 'iniciar')}>
          Iniciar hotspot
        </Botao>
      {/if}
      {#if admin && estado?.liberado}
        <Botao disabled={ocupado} onclick={() => (dialogo = 'bloquear')}>Bloquear TX</Botao>
      {/if}
    </div>
    <p class="nota">
      A parada rápida fica no alto da tela e na barra inferior enquanto o MMDVMHost roda. Na tela
      da estação ela funciona sem login.
    </p>
  </section>

  <div class="direita">
    <section class="cartao" aria-label="Tabela de canais">
      <header>
        <h2>Canais da Anatel</h2>
        <small>versão {estado?.faixas.versao ?? '…'}</small>
      </header>
      {#if estado}
        <details class="plano" data-testid="plano-canais">
          <summary>
            {canais.length} canais pelo Ato 926/2024, classes {estado.faixas.classes.join(', ')}.
            Ver o plano
          </summary>
          <table class="faixas">
            <tbody>
              {#each linhas as l (l.modo + l.plano)}
                <tr>
                  <td>{l.modo === 'simplex' ? 'IVG' : 'Repetidora'}</td>
                  <td><strong>{l.faixa}</strong></td>
                  <td class="mono">{l.rx}</td>
                  <td class="mono">{l.deslocamento ? `TX ${l.deslocamento}` : 'RX = TX'}</td>
                  <td>{l.canais} canais</td>
                </tr>
              {/each}
            </tbody>
          </table>
          <p class="fraco">
            Subfaixas de satélite recusadas:
            {estado.faixas.recusar.map((r) => intervalo(r.inicio_hz, r.fim_hz)).join(' e ')}.
          </p>
        </details>
        <p class="validacao" class:pendente={!validacao} data-testid="faixas-validacao">
          {#if validacao}
            Conferida com a regulamentação por {validacao.validado_por} em
            {quando(validacao.validado_em)}.
          {:else}
            Ainda não conferida. Confira com a regulamentação da Anatel em vigor antes de liberar o
            TX.
          {/if}
        </p>
        {#if admin && !validacao}
          <Botao disabled={ocupado} onclick={() => (dialogo = 'validar')}>
            Conferi com a regulamentação
          </Botao>
        {/if}
      {/if}
    </section>

    {#if admin}
      <section class="cartao formulario" aria-label="Configurar a transmissão">
        <header>
          <h2>Configurar e liberar</h2>
          <button class="link" disabled={ocupado} onclick={importar} data-testid="tx-importar">
            Importar do MMDVMHost
          </button>
        </header>
        <div class="campos">
          <label>
            Indicativo
            <input
              bind:value={indicativo}
              maxlength="10"
              autocomplete="off"
              autocapitalize="characters"
              data-testid="tx-indicativo"
            />
          </label>
          <div class="campo">
            <span>Classe</span>
            <div class="classes" role="radiogroup" aria-label="Classe da licença">
              {#each ['A', 'B', 'C'] as const as c (c)}
                <button
                  role="radio"
                  aria-checked={classe === c}
                  onclick={() => (classe = c)}
                  data-testid="tx-classe-{c}">{c}</button
                >
              {/each}
            </div>
          </div>
          <div class="campo">
            <span>Modo</span>
            <div class="opcoes" role="radiogroup" aria-label="Modo do hotspot">
              {#each ['simplex', 'duplex'] as const as m (m)}
                <button
                  role="radio"
                  aria-checked={modo === m}
                  onclick={() => escolherModo(m)}
                  data-testid="tx-modo-{m}">{NOME_MODO[m]}</button
                >
              {/each}
            </div>
          </div>
        </div>
        <div class="campos canal">
          <div class="campo">
            <span>Faixa</span>
            <div class="opcoes" role="radiogroup" aria-label="Faixa">
              {#each faixasModo as f (f)}
                <button
                  role="radio"
                  aria-checked={faixa === f}
                  onclick={() => escolherFaixa(f)}
                  data-testid="tx-faixa-{f}">{f}</button
                >
              {/each}
            </div>
          </div>
          <label>
            Canal {modo === 'duplex' ? '(RX / TX, MHz)' : '(MHz)'}
            <select bind:value={chave} class="mono" data-testid="tx-canal">
              <option value="" disabled>Escolha o canal</option>
              {#each planos as p (p.plano)}
                <optgroup label={planos.length > 1 ? `Plano ${p.plano} MHz` : `${faixa}`}>
                  {#each p.canais as c (chaveCanal(c))}
                    <option value={chaveCanal(c)}>{rotuloCanal(c)}</option>
                  {/each}
                </optgroup>
              {/each}
            </select>
          </label>
        </div>
        {#if foraDoPlano}
          <p class="aviso" data-testid="tx-fora-do-plano">
            ⚠ O MMDVMHost está com RX {mhz(foraDoPlano.rx)} / TX {mhz(foraDoPlano.tx)} MHz, que não
            é canal do plano da Anatel. Escolha um canal e acerte o arquivo do MMDVMHost.
          </p>
        {/if}
        {#if importado}
          <p class="importado" data-testid="tx-importado">
            Lido de <span class="mono">{importado.arquivo}</span>{importado.sistema
              ? ` (${importado.sistema})`
              : ''}:
            {importado.duplex ? 'duplex' : importado.duplex === false ? 'simplex' : ''}
            {#if importado.dmr_id}· DMR ID {importado.dmr_id}{/if}
            {#if importado.cor_dmr !== null}· cor {importado.cor_dmr}{/if}
            {#if importado.modos.length}· modos {importado.modos.join(', ')}{/if}
            {#if importado.porta_modem}· placa em <span class="mono">{importado.porta_modem}</span>{/if}
          </p>
        {/if}
        <label class="responsavel">
          <input type="checkbox" bind:checked={responsavel} data-testid="tx-responsavel" />
          Sou o titular ou o responsável por esta estação e pela transmissão do hotspot.
        </label>
        <div class="botoes">
          <Botao
            variante="primario"
            disabled={!formularioOk || ocupado}
            onclick={conferir}
            data-testid="tx-conferir"
          >
            Conferir mudança
          </Botao>
          {#if canal}
            <small data-testid="tx-canal-escolhido">{canal.nome} · {canal.fonte}</small>
          {/if}
        </div>
      </section>
    {:else}
      <section class="cartao entrar" data-testid="tx-precisa-admin">
        <p>
          {acesso.estado?.usuario
            ? 'Só o administrador configura e libera a transmissão.'
            : 'Para configurar e liberar a transmissão, entre como administrador.'}
        </p>
        {#if !acesso.estado?.usuario}
          <Botao variante="primario" onclick={irAcesso}>Entrar</Botao>
        {/if}
      </section>
    {/if}
    {#if erro}<p class="erro">{erro}</p>{/if}
  </div>
</div>

{#if dialogo === 'validar' && estado}
  <Dialogo
    titulo="Conferir a tabela de faixas"
    textoConfirmar="Conferi"
    onconfirmar={() => acao(() => api.validarFaixas(), 'Tabela de canais marcada como conferida.')}
    oncancelar={() => (dialogo = null)}
  >
    <p>
      Confirmo que conferi a tabela de canais versão <strong>{estado.faixas.versao}</strong>
      (Ato 926/2024, Tabelas LII e LIII) com a regulamentação da Anatel em vigor.
    </p>
    <p class="fraco">Se a tabela mudar numa atualização, será preciso conferir de novo.</p>
  </Dialogo>
{:else if dialogo === 'confirmar' && preparado}
  <Dialogo
    titulo="Liberar o TX do hotspot"
    textoConfirmar="Liberar"
    variante="perigo"
    segurarMs={1500}
    onconfirmar={confirmar}
    oncancelar={() => {
      preparado = null;
      dialogo = null;
    }}
  >
    <p>Canal: <strong>{preparado.canal.nome}</strong></p>
    <p>O que vai mudar:</p>
    <ul class="mudancas" data-testid="tx-mudancas">
      {#each preparado.mudancas as m (m.campo)}
        <li>
          <strong>{rotuloCampo(m.campo)}</strong>
          <span class="mono">{valorCampo(m.campo, m.antes)} → {valorCampo(m.campo, m.depois)}</span>
        </li>
      {:else}
        <li>Nada muda na configuração; a liberação é confirmada de novo.</li>
      {/each}
    </ul>
    {#each preparado.avisos as a (a)}<p class="aviso">⚠ {a}</p>{/each}
    <p class="fraco">
      Depois de liberado, o hotspot só transmite quando o MMDVMHost estiver rodando. Válido por
      2 minutos.
    </p>
  </Dialogo>
{:else if dialogo === 'iniciar' && config}
  <Dialogo
    titulo="Iniciar o hotspot"
    textoConfirmar="Iniciar"
    variante="perigo"
    segurarMs={1500}
    onconfirmar={() => acao(() => api.iniciarHotspot(), 'MMDVMHost iniciado.')}
    oncancelar={() => (dialogo = null)}
  >
    <p>
      O MMDVMHost passa a rodar e o hotspot pode transmitir em
      <strong class="mono">{mhz(config.tx_hz)} MHz</strong> com o indicativo
      <strong>{config.indicativo}</strong>.
    </p>
  </Dialogo>
{:else if dialogo === 'bloquear'}
  <Dialogo
    titulo="Bloquear o TX"
    textoConfirmar="Bloquear"
    onconfirmar={() => acao(() => api.bloquearTx(), 'TX do hotspot bloqueado.')}
    oncancelar={() => (dialogo = null)}
  >
    <p>
      O TX fica bloqueado até ser configurado e confirmado de novo.
      {rodando ? 'O MMDVMHost continua rodando: use também a parada rápida.' : ''}
    </p>
  </Dialogo>
{/if}

<style>
  .transmissao {
    flex: 1;
    min-height: 0;
    min-width: 0;
    display: grid;
    grid-template-columns: 330px minmax(0, 1fr);
    gap: var(--espaco);
    padding: 8px var(--espaco) var(--espaco);
  }
  .cartao {
    display: flex;
    flex-direction: column;
    gap: 6px;
    min-height: 0;
    padding: 10px 14px;
    border-radius: var(--raio);
    border: 1px solid var(--borda);
    background: linear-gradient(180deg, var(--fundo-cartao), var(--fundo-elevado));
  }
  .situacao {
    overflow-y: auto;
  }
  .direita {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-height: 0;
    overflow-y: auto;
  }
  header {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  h2,
  h3 {
    margin: 0 auto 0 0;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--texto-suave);
  }
  h3 {
    margin-top: 6px;
  }
  small {
    font-size: 12px;
    color: var(--texto-suave);
  }
  .tx {
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 10px 12px;
    border-radius: 12px;
    border: 1px solid var(--borda);
    background: var(--fundo-elevado);
  }
  .tx .rotulo {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--texto-fraco);
  }
  .tx strong {
    font-size: 26px;
    color: var(--texto-suave);
  }
  .tx.liberado {
    border-color: color-mix(in srgb, var(--ambar) 55%, var(--borda));
  }
  .tx.liberado strong {
    color: var(--ambar);
  }
  .config {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 2px 10px;
    margin: 0;
    font-size: 13px;
  }
  .config dt {
    color: var(--texto-fraco);
  }
  .config dd {
    margin: 0;
  }
  .servicos {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .servicos li {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 30px;
    font-size: 14px;
  }
  .servicos i {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: var(--texto-fraco);
  }
  .servicos .ativo i {
    background: var(--ok);
  }
  .servicos .falha i {
    background: var(--perigo);
  }
  .servicos small {
    margin-left: auto;
  }
  .botoes {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    margin-top: 4px;
  }
  .nota,
  .fraco {
    margin: 4px 0 0;
    font-size: 12px;
    color: var(--texto-fraco);
  }
  .faixas {
    border-collapse: collapse;
    font-size: 14px;
  }
  .faixas td {
    padding: 3px 14px 3px 0;
  }
  .validacao {
    margin: 0;
    font-size: 13px;
    color: var(--ok);
  }
  .validacao.pendente {
    color: var(--ambar);
  }
  .direita > .cartao {
    flex: none;
  }
  .faltando {
    color: var(--perigo);
  }
  .direita :global(.botao) {
    align-self: flex-start;
  }
  .campos {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    gap: 8px;
  }
  label,
  .campo {
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-size: 12px;
    color: var(--texto-suave);
  }
  input:not([type='checkbox']) {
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
  input:focus {
    outline: 2px solid var(--destaque);
    outline-offset: -1px;
  }
  .classes,
  .opcoes {
    display: flex;
    gap: 4px;
  }
  .opcoes button {
    min-height: var(--toque);
    padding: 0 12px;
    border: 1px solid var(--borda);
    border-radius: 10px;
    background: var(--fundo);
    color: var(--texto-suave);
    font: inherit;
    font-size: 14px;
    font-weight: 600;
    white-space: nowrap;
    cursor: pointer;
  }
  .opcoes button[aria-checked='true'] {
    color: var(--destaque);
    border-color: var(--destaque);
    box-shadow: inset 0 0 0 1px var(--destaque);
  }
  select {
    min-height: var(--toque);
    min-width: 0;
    padding: 0 8px;
    border: 1px solid var(--borda);
    border-radius: 10px;
    background: var(--fundo);
    color: var(--texto);
    font-size: 16px;
  }
  .campos.canal {
    grid-template-columns: auto minmax(0, 1fr);
  }
  .plano summary {
    cursor: pointer;
    font-size: 13px;
    color: var(--texto-suave);
    min-height: 32px;
    display: flex;
    align-items: center;
  }
  .regras {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .regras li {
    display: flex;
    gap: 8px;
    align-items: flex-start;
    font-size: 13px;
  }
  .regras li div {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }
  .regras small {
    font-size: 11px;
  }
  .regras i {
    flex: none;
    width: 9px;
    height: 9px;
    margin-top: 5px;
    border-radius: 50%;
    background: var(--ok);
  }
  .regras .falta i {
    background: var(--perigo);
  }
  .regras .falta span {
    color: var(--perigo);
  }
  .regras .conferir i {
    background: var(--ambar);
  }
  .classes button {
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
  .classes button[aria-checked='true'] {
    color: var(--destaque);
    border-color: var(--destaque);
    box-shadow: inset 0 0 0 1px var(--destaque);
  }
  .responsavel {
    flex-direction: row;
    align-items: center;
    gap: 10px;
    min-height: var(--toque);
    font-size: 14px;
    color: var(--texto);
    cursor: pointer;
  }
  .responsavel input {
    width: 26px;
    height: 26px;
    accent-color: var(--destaque);
  }
  .link {
    min-height: 40px;
    padding: 0 10px;
    border: 0;
    background: none;
    color: var(--destaque);
    font: inherit;
    font-size: 14px;
    font-weight: 600;
    cursor: pointer;
  }
  .entrar {
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .entrar p {
    margin: 0;
  }
  .erro {
    color: var(--perigo);
  }
  .perigo {
    margin: 0;
    padding: 8px 10px;
    border-radius: 10px;
    font-size: 13px;
    font-weight: 600;
    color: var(--perigo);
    background: color-mix(in srgb, var(--perigo) 14%, transparent);
  }
  .mudancas {
    margin: 4px 0 8px;
    padding-left: 18px;
  }
  .mudancas li {
    margin: 3px 0;
  }
  .mudancas strong {
    display: inline-block;
    min-width: 90px;
  }
  .importado {
    margin: 0;
    font-size: 12px;
    color: var(--texto-suave);
  }
  .aviso {
    margin: 6px 0;
    color: var(--ambar);
  }
</style>
