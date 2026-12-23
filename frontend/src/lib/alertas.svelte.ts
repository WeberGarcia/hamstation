// SPDX-License-Identifier: GPL-3.0-or-later
// Central de alertas na tela: histórico, contagem de não lidos, aviso e som.

import { api } from './api';
import { avisos, type TipoAviso } from './avisos.svelte';
import { descanso } from './descanso.svelte';
import { tocarAlerta } from './som';
import { tempoReal } from './tempoReal.svelte';
import type { Alerta, CategoriaAlerta, NivelAlerta, PreferenciasAlertas } from './tipos';

const TIPO_AVISO: Record<NivelAlerta, TipoAviso> = {
  info: 'info',
  atencao: 'atencao',
  perigo: 'erro',
};

class CentralAlertas {
  lista = $state<Alerta[]>([]);
  naoLidos = $state(0);
  categorias = $state<CategoriaAlerta[]>([]);
  preferencias = $state<PreferenciasAlertas | null>(null);
  carregado = $state(false);
  #maiorId = 0;

  async iniciar() {
    // Ouve antes de carregar para não perder nada; o que já veio pela API é ignorado pelo id.
    tempoReal.ouvir('alertas.novo', (m) => this.#receber(m.dados as unknown as Alerta));
    tempoReal.ouvir('alertas.resumo', (m) => {
      this.naoLidos = (m.dados as { nao_lidos: number }).nao_lidos;
    });
    await this.recarregar();
  }

  async recarregar() {
    const [lista, categorias, preferencias] = await Promise.all([
      api.alertas(),
      api.categoriasAlerta(),
      api.preferenciasAlerta(),
    ]);
    this.lista = lista;
    this.categorias = categorias;
    this.preferencias = preferencias;
    this.naoLidos = lista.filter((a) => !a.lido_em).length;
    this.#maiorId = Math.max(this.#maiorId, ...lista.map((a) => a.id), 0);
    this.carregado = true;
  }

  #receber(alerta: Alerta) {
    // Só avisa o que é realmente novo: ao reconectar, o servidor repete o último alerta.
    if (!this.carregado || alerta.id <= this.#maiorId) return;
    this.#maiorId = alerta.id;
    this.lista = [alerta, ...this.lista].slice(0, 200);
    if (alerta.silencioso) return;
    // Perigo acorda a tela, mesmo no descanso.
    if (alerta.nivel === 'perigo') descanso.acordar();
    avisos.mostrar(alerta.titulo, TIPO_AVISO[alerta.nivel], alerta.nivel === 'perigo' ? 10000 : 6000);
    if (this.preferencias?.som !== false) tocarAlerta(alerta.nivel);
  }

  async marcarLidos(ids?: number[]) {
    await api.marcarLidos(ids);
    const agora = new Date().toISOString();
    this.lista = this.lista.map((a) =>
      !a.lido_em && (!ids || ids.includes(a.id)) ? { ...a, lido_em: agora } : a,
    );
  }

  async salvarPreferencias(p: PreferenciasAlertas) {
    this.preferencias = await api.salvarPreferenciasAlerta(p);
  }
}

export const alertas = new CentralAlertas();
