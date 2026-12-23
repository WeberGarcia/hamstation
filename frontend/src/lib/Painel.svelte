<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<script lang="ts">
  import Cartao from './components/Cartao.svelte';
  import Medidor from './components/Medidor.svelte';
  import { duracao } from './formato';
  import { navegacao } from './navegacao.svelte';
  import { relogio } from './relogio.svelte';
  import { tempoReal } from './tempoReal.svelte';
  import type { Estacao, EstadoModulos, StatusSistema } from './tipos';

  let { estacao, modulosIniciais }: { estacao: Estacao; modulosIniciais: Record<string, string> } =
    $props();

  const status = $derived(tempoReal.ultimo<StatusSistema>('system.status'));
  const modulosMsg = $derived(tempoReal.ultimo<EstadoModulos>('sistema.modulos'));
  const modulos = $derived(modulosMsg?.dados.modulos ?? modulosIniciais);

  const nomesModulos: Record<string, string> = {
    system: 'Sistema',
    propagacao: 'Propagação',
    clima: 'Meteorologia',
    satelites: 'Satélites',
    redes: 'Redes',
    aprs: 'APRS',
    mmdvm: 'Hotspot',
    dx: 'DX Monitor',
  };
  const rotulosEstado: Record<string, string> = {
    ok: 'Funcionando',
    iniciando: 'Iniciando',
    falha: 'Com falha',
    encerrado: 'Encerrado',
  };

  function oumVazio(valor: string | number | null) {
    return valor == null || valor === '' ? null : String(valor);
  }
</script>

<main class="painel">
  <Cartao titulo="Estação" fonte="cadastro local" classe="estacao">
    <div class="indicativo mono">{estacao.indicativo}</div>
    <div class="operador">{estacao.operador}</div>
    <div class="local">
      {estacao.cidade}{estacao.estado ? `, ${estacao.estado}` : ''} · {estacao.pais}
    </div>
    <dl>
      {#each [['Grid locator', estacao.grid_locator], ['DMR ID', estacao.dmr_id], ['Classe da licença', estacao.classe_licenca], ['Fuso horário', estacao.fuso_horario]] as [rotulo, valor] (rotulo)}
        <div>
          <dt>{rotulo}</dt>
          {#if oumVazio(valor)}
            <dd class="mono">{valor}</dd>
          {:else}
            <dd class="vazio">não informado</dd>
          {/if}
        </div>
      {/each}
    </dl>
  </Cartao>

  <Cartao
    titulo="Computador"
    fonte={status?.fonte}
    obtidoEm={status?.obtido_em}
    natureza={status?.natureza}
    classe="computador"
  >
    {#if status}
      <div class="medidores">
        <Medidor rotulo="CPU" valor={status.dados.cpu_percent} />
        <Medidor rotulo="Memória" valor={status.dados.memoria_percent} />
      </div>
      <div class="pares">
        <div>
          <span>Temperatura</span>
          <strong class="mono">
            {status.dados.temperatura_cpu == null ? '—' : `${status.dados.temperatura_cpu} °C`}
          </strong>
        </div>
        <div>
          <span>Ligado há</span>
          <strong class="mono">{duracao(new Date(status.dados.ligado_desde), relogio.agora)}</strong>
        </div>
      </div>
    {:else}
      <p class="aguardando">Aguardando dados…</p>
    {/if}
  </Cartao>

  <Cartao
    titulo="Internet"
    fonte={status ? 'teste de conexão local' : undefined}
    obtidoEm={status?.obtido_em}
    natureza={status?.natureza}
    classe="internet"
  >
    {#if status}
      <div class="internet-estado" class:offline={!status.dados.internet.online}>
        {status.dados.internet.online ? 'Conectado' : 'Sem conexão'}
      </div>
      <div class="pares">
        <div>
          <span>Latência</span>
          <strong class="mono">
            {status.dados.internet.latencia_ms == null ? '—' : `${status.dados.internet.latencia_ms} ms`}
          </strong>
        </div>
      </div>
    {:else}
      <p class="aguardando">Aguardando dados…</p>
    {/if}
  </Cartao>

  <Cartao
    titulo="Módulos"
    fonte="supervisor"
    classe="modulos"
  >
    <ul>
      {#each Object.entries(modulos) as [nome, estado] (nome)}
        <li>
          <span class="ponto {estado}" aria-hidden="true"></span>
          <span>{nomesModulos[nome] ?? nome}</span>
          <span class="estado-modulo">{rotulosEstado[estado] ?? estado}</span>
        </li>
      {/each}
    </ul>
    <p class="nota">
      Cada módulo roda separado: a falha de um não derruba os outros.
      <button class="link" onclick={() => navegacao.ir('fontes')}>Ver fontes de dados</button>
    </p>
  </Cartao>
</main>

<style>
  .painel {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: 1.15fr 1fr 1fr;
    grid-template-rows: 1fr 1fr;
    gap: var(--espaco);
    padding: var(--espaco);
  }
  .painel :global(.estacao) {
    grid-row: 1 / 3;
  }
  .painel :global(.modulos) {
    grid-column: 3;
    grid-row: 1 / 3;
  }
  .indicativo {
    font-size: 52px;
    font-weight: 700;
    line-height: 1;
    letter-spacing: 0.02em;
    background: linear-gradient(90deg, var(--destaque), #8af0e6);
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
  }
  .operador {
    margin-top: 8px;
    font-size: 18px;
    font-weight: 600;
  }
  .local {
    color: var(--texto-suave);
    font-size: 14px;
  }
  dl {
    margin: 18px 0 0;
    display: grid;
    gap: 10px;
  }
  dl div {
    display: flex;
    justify-content: space-between;
    border-bottom: 1px solid var(--borda);
    padding-bottom: 6px;
  }
  dt {
    color: var(--texto-suave);
    font-size: 13px;
  }
  dd {
    margin: 0;
    font-size: 13px;
    font-weight: 600;
  }
  dd.vazio {
    color: var(--texto-fraco);
    font-weight: 400;
    font-style: italic;
  }
  .medidores {
    display: grid;
    gap: 12px;
  }
  .pares {
    margin-top: 14px;
    display: grid;
    gap: 8px;
  }
  .pares div {
    display: flex;
    justify-content: space-between;
    font-size: 13px;
  }
  .pares span {
    color: var(--texto-suave);
  }
  .internet-estado {
    font-size: 26px;
    font-weight: 700;
    color: var(--ok);
  }
  .internet-estado.offline {
    color: var(--perigo);
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
  }
  li {
    display: grid;
    grid-template-columns: auto 1fr auto;
    align-items: center;
    gap: 8px;
    min-height: var(--toque);
    padding: 0 12px;
    border-radius: 10px;
    background: var(--fundo);
  }
  .estado-modulo {
    font-size: 12px;
    color: var(--texto-suave);
  }
  .ponto {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--texto-fraco);
  }
  .ponto.ok {
    background: var(--ok);
    box-shadow: 0 0 8px var(--ok);
  }
  .ponto.falha {
    background: var(--perigo);
  }
  .ponto.iniciando {
    background: var(--alerta);
  }
  .nota,
  .aguardando {
    font-size: 12px;
    color: var(--texto-fraco);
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

  @media (max-width: 900px) {
    .painel {
      grid-template-columns: 1fr;
      grid-template-rows: none;
    }
    .painel :global(.estacao),
    .painel :global(.modulos) {
      grid-column: auto;
      grid-row: auto;
    }
  }
</style>
