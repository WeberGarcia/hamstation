// SPDX-License-Identifier: GPL-3.0-or-later
// Navegação pelo endereço (#/propagacao): funciona com voltar/avançar do navegador
// e permite abrir um módulo direto, por exemplo num favorito.

import { ROTA_INICIAL, rotaPorId, type Rota } from './rotas';

function lerEndereco(): Rota {
  const id = location.hash.replace(/^#\/?/, '');
  return id ? rotaPorId(id) : ROTA_INICIAL;
}

class Navegacao {
  atual = $state<Rota>(ROTA_INICIAL);
  menuAberto = $state(false);

  iniciar() {
    this.atual = lerEndereco();
    window.addEventListener('hashchange', () => {
      this.atual = lerEndereco();
      this.menuAberto = false;
    });
  }

  ir(id: string) {
    this.menuAberto = false;
    location.hash = `/${id}`;
  }
}

export const navegacao = new Navegacao();
