// SPDX-License-Identifier: GPL-3.0-or-later
// Spots de DX na tela: carrega os guardados pela estação e recebe os novos ao vivo.

import { api } from './api';
import {
  SEM_PROCURADOS,
  filtrarSpots,
  lerFiltros,
  mesclarSpots,
  type FiltrosDx,
} from './dx';
import { tempoReal } from './tempoReal.svelte';
import type { EstadoDx, ProcuradosDx, SpotDx } from './tipos';

const CHAVE_FILTROS = 'hamstation.dx.filtros';

class ListaDx {
  spots = $state<SpotDx[]>([]);
  carregado = $state(false);
  filtros = $state<FiltrosDx>(lerFiltros(globalThis.localStorage?.getItem(CHAVE_FILTROS) ?? null));
  filtrados = $derived(filtrarSpots(this.spots, this.filtros));
  procurados = $state<ProcuradosDx>({ ...SEM_PROCURADOS });

  async salvarProcurados(p: ProcuradosDx) {
    this.procurados = await api.salvarProcurados(p);
  }

  definirFiltros(f: FiltrosDx) {
    this.filtros = f;
    try {
      localStorage.setItem(CHAVE_FILTROS, JSON.stringify(f));
    } catch {
      /* navegador sem armazenamento: o filtro vale só nesta sessão */
    }
  }

  get estado(): EstadoDx | undefined {
    return tempoReal.ultimo<EstadoDx>('dx.estado')?.dados;
  }

  async iniciar() {
    // Ouve antes de carregar: o que chegar nesse meio-tempo não se perde nem duplica.
    tempoReal.ouvir('dx.spot', (m) => {
      this.spots = mesclarSpots(this.spots, [m.dados as unknown as SpotDx]);
    });
    api.procurados().then(
      (p) => (this.procurados = p),
      () => {
        /* sem os procurados, a lista só não ganha o destaque */
      },
    );
    try {
      this.spots = mesclarSpots(this.spots, await api.spots());
    } finally {
      this.carregado = true;
    }
  }
}

export const dx = new ListaDx();
