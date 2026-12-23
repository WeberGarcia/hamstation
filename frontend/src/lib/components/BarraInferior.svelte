<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!--
  Barra inferior da estação (seção 18). Mostra só dados reais: os últimos
  indicativos ouvidos no hotspot e o resumo do dia vêm do módulo MMDVM.
  Enquanto o MMDVMHost roda, a parada rápida fica sempre à mão (seção 16.1).
-->
<script lang="ts">
  import { alertas } from '../alertas.svelte';
  import { descanso } from '../descanso.svelte';
  import { qualidadeInternet } from '../formato';
  import { navegacao } from '../navegacao.svelte';
  import { preferencias } from '../preferencias.svelte';
  import { tempoReal } from '../tempoReal.svelte';
  import { destino, plural } from '../mmdvm';
  import type { EstadoMmdvm, StatusSistema } from '../tipos';
  import BotaoParar from './BotaoParar.svelte';
  import Icone from './Icone.svelte';

  const status = $derived(tempoReal.ultimo<StatusSistema>('system.status')?.dados);
  const internet = $derived(
    status ? qualidadeInternet(status.internet.online ? status.internet.latencia_ms : null) : null,
  );

  const hotspot = $derived(tempoReal.ultimo<EstadoMmdvm>('mmdvm.estado')?.dados);
  const ouvidos = $derived.by(() => {
    if (!hotspot) return '';
    const vistos = new Set<string>();
    const lista: string[] = [];
    for (const t of [...Object.values(hotspot.no_ar), ...hotspot.ultimas]) {
      if (!t?.de || t.resultado === 'rejeitado' || vistos.has(t.de)) continue;
      vistos.add(t.de);
      lista.push(`${t.de} ${destino(t)}`);
      if (lista.length === 4) break;
    }
    return lista.join(' · ');
  });

  function alternarNoturno() {
    preferencias.definir({ noturno: preferencias.noturnoAtivo ? 'desligado' : 'ligado' });
  }
</script>

<footer class="barra-inferior">
  <span class="conexao {tempoReal.estado}">
    <span class="ponto" aria-hidden="true"></span>
    {tempoReal.estado === 'ao_vivo'
      ? 'Ao vivo'
      : tempoReal.estado === 'conectando'
        ? 'Conectando…'
        : 'Reconectando…'}
  </span>

  <span class="ouvidos" data-testid="barra-ouvidos">
    {#if ouvidos}
      Hotspot: <strong>{ouvidos}</strong>
      {#if hotspot?.dia}· hoje {plural(hotspot.dia.transmissoes, 'chamada')}{/if}
    {:else}
      Hotspot: {hotspot?.leitura_texto ?? 'aguardando'}
    {/if}
  </span>

  <span class="internet" data-testid="qualidade-internet">
    Internet
    {#if internet && status}
      <strong class={internet.tom}>
        {status.internet.online ? `${status.internet.latencia_ms} ms · ` : ''}{internet.texto}
      </strong>
    {:else}
      <strong>…</strong>
    {/if}
  </span>

  <BotaoParar compacto />

  <div class="acoes">
    <button
      class="acao"
      aria-label="Alertas{alertas.naoLidos ? ` (${alertas.naoLidos} não lidos)` : ''}"
      onclick={() => navegacao.ir('alertas')}
    >
      <Icone nome="alertas" tamanho={20} />
      {#if alertas.naoLidos}<span class="numero">{alertas.naoLidos}</span>{/if}
    </button>
    <button
      class="acao"
      aria-label="Modo noturno"
      aria-pressed={preferencias.noturnoAtivo}
      onclick={alternarNoturno}
    >
      <Icone nome="lua" tamanho={20} />
    </button>
    <button class="acao" aria-label="Descanso de tela" onclick={() => descanso.descansar()}>
      <Icone nome="descanso" tamanho={20} />
    </button>
  </div>
</footer>

<style>
  .barra-inferior {
    display: flex;
    align-items: center;
    gap: 16px;
    height: 56px;
    padding: 0 6px 0 16px;
    font-size: 13px;
    color: var(--texto-suave);
    border-top: 1px solid var(--borda);
    background: var(--fundo-elevado);
  }
  .conexao {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    white-space: nowrap;
  }
  .ponto {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--alerta);
  }
  .ao_vivo .ponto {
    background: var(--ok);
    animation: pulso 2s ease-in-out infinite;
  }
  @keyframes pulso {
    50% {
      opacity: 0.35;
    }
  }
  .ouvidos {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--texto-fraco);
  }
  .internet {
    white-space: nowrap;
  }
  strong {
    margin-left: 4px;
    color: var(--texto);
  }
  strong.ok {
    color: var(--ok);
  }
  strong.alerta {
    color: var(--alerta);
  }
  strong.perigo {
    color: var(--perigo);
  }
  .acoes {
    display: flex;
    gap: 6px;
  }
  .acao {
    position: relative;
    display: grid;
    place-items: center;
    width: var(--toque);
    height: var(--toque);
    border-radius: 10px;
    border: 1px solid var(--borda);
    background: var(--fundo-cartao);
    color: var(--texto-suave);
    cursor: pointer;
  }
  .acao[aria-pressed='true'] {
    border-color: var(--ambar);
    color: var(--ambar);
  }
  .numero {
    position: absolute;
    top: -5px;
    right: -5px;
    min-width: 18px;
    height: 18px;
    padding: 0 4px;
    border-radius: 999px;
    background: var(--alerta);
    color: #1a1204;
    font-size: 10px;
    font-weight: 800;
    line-height: 18px;
  }
</style>
