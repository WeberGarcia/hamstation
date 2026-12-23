<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<script lang="ts">
  import { onMount } from 'svelte';

  import { acesso } from './lib/acesso.svelte';
  import { alertas } from './lib/alertas.svelte';
  import Avisos from './lib/components/Avisos.svelte';
  import TecladoTela from './lib/components/TecladoTela.svelte';
  import { quiosque } from './lib/quiosque.svelte';
  import BarraInferior from './lib/components/BarraInferior.svelte';
  import BarraSuperior from './lib/components/BarraSuperior.svelte';
  import DescansoTela from './lib/components/DescansoTela.svelte';
  import { descanso } from './lib/descanso.svelte';
  import { dx } from './lib/dx.svelte';
  import FaixaDemo from './lib/components/FaixaDemo.svelte';
  import Menu from './lib/components/Menu.svelte';
  import { navegacao } from './lib/navegacao.svelte';
  import PaginaAlertas from './lib/paginas/Alertas.svelte';
  import Configuracoes from './lib/paginas/Configuracoes.svelte';
  import Clima from './lib/paginas/Clima.svelte';
  import Satelites from './lib/paginas/Satelites.svelte';
  import Aprs from './lib/paginas/Aprs.svelte';
  import Redes from './lib/paginas/Redes.svelte';
  import Mmdvm from './lib/paginas/Mmdvm.svelte';
  import Dx from './lib/paginas/Dx.svelte';
  import Propagacao from './lib/paginas/Propagacao.svelte';
  import EmBreve from './lib/paginas/EmBreve.svelte';
  import Fontes from './lib/paginas/Fontes.svelte';
  import { preferencias } from './lib/preferencias.svelte';
  import { api } from './lib/api';
  import Painel from './lib/Painel.svelte';
  import PrimeiraConfiguracao from './lib/paginas/PrimeiraConfiguracao.svelte';
  import { tempoReal } from './lib/tempoReal.svelte';
  import type { Estacao, Saude } from './lib/tipos';

  let estacao = $state<Estacao | null>(null);
  let saude = $state<Saude | null>(null);
  let erro = $state('');

  const demo = $derived(tempoReal.versao ? tempoReal.demo : (saude?.demo ?? false));

  onMount(async () => {
    preferencias.iniciar();
    quiosque.iniciar();
    navegacao.iniciar();
    descanso.iniciar();
    tempoReal.iniciar(
      'system.*,sistema.*,alertas.*,propagacao.*,dx.*,clima.*,satelites.*,redes.*,aprs.*,mmdvm.*',
    );
    dx.iniciar();
    alertas.iniciar().catch(() => {});
    void acesso.carregar();
    try {
      [estacao, saude] = await Promise.all([api.estacao(), api.saude()]);
    } catch (e) {
      erro = e instanceof Error ? e.message : String(e);
    }
  });

  /** Depois do assistente ou de uma edição: o cadastro novo vale na hora. */
  async function recarregarEstacao() {
    estacao = await api.estacao();
  }
</script>

<div class="tela">
  <BarraSuperior
    indicativo={estacao ? (estacao.indicativo ?? 'Não configurada') : '…'}
    fuso={estacao?.fuso_horario ?? 'America/Sao_Paulo'}
  />
  {#if demo}
    <FaixaDemo />
  {/if}

  <div class="conteudo">
    {#if estacao && !estacao.configurada}
      <PrimeiraConfiguracao onconcluir={recarregarEstacao} />
    {:else if navegacao.atual.id === 'configuracoes'}
      <Configuracoes {estacao} versao={saude?.versao ?? ''} onsalvar={recarregarEstacao} />
    {:else if navegacao.atual.id === 'propagacao'}
      <Propagacao {estacao} />
    {:else if navegacao.atual.id === 'dx'}
      <Dx {estacao} />
    {:else if navegacao.atual.id === 'clima'}
      <Clima {estacao} />
    {:else if navegacao.atual.id === 'satelites'}
      <Satelites {estacao} />
    {:else if navegacao.atual.id === 'aprs'}
      <Aprs {estacao} />
    {:else if navegacao.atual.id === 'redes'}
      <Redes {estacao} />
    {:else if navegacao.atual.id === 'mmdvm'}
      <Mmdvm {estacao} />
    {:else if navegacao.atual.id === 'alertas'}
      <PaginaAlertas fuso={estacao?.fuso_horario ?? 'America/Sao_Paulo'} />
    {:else if navegacao.atual.id === 'fontes'}
      <Fontes />
    {:else if navegacao.atual.id !== 'painel'}
      <EmBreve rota={navegacao.atual} />
    {:else if estacao && saude}
      <Painel {estacao} modulosIniciais={saude.modulos} />
    {:else if erro}
      <p class="erro">Não foi possível falar com o servidor: {erro}</p>
    {:else}
      <p class="carregando">Carregando…</p>
    {/if}
    {#if navegacao.menuAberto}
      <Menu />
    {/if}
  </div>

  <BarraInferior />
</div>

<Avisos />
<TecladoTela />

{#if descanso.ativo}
  <DescansoTela
    indicativo={estacao?.indicativo ?? ''}
    fuso={estacao?.fuso_horario ?? 'America/Sao_Paulo'}
  />
{/if}

<style>
  .tela {
    display: flex;
    flex-direction: column;
    min-height: 100vh;
    height: 100vh;
    box-sizing: border-box;
    /* Com o teclado na tela aberto, a interface encolhe para o campo ficar à vista. */
    padding-bottom: var(--altura-teclado, 0px);
  }
  .conteudo {
    position: relative;
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }
  .erro,
  .carregando {
    flex: 1;
    padding: 24px;
    color: var(--texto-suave);
  }
  @media (max-width: 900px) {
    .tela {
      height: auto;
    }
  }
</style>
