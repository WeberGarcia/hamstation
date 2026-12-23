// SPDX-License-Identifier: GPL-3.0-or-later
// Quem está conectado neste navegador (seção 16.2). O cookie da sessão é
// HttpOnly; aqui fica só o perfil e o código CSRF que acompanha cada pedido.

import { api, definirCsrf } from './api';
import type { EstadoAcesso, Perfil } from './tipos';

const NIVEL: Record<Perfil, number> = { visitante: 0, operador: 1, administrador: 2 };

class Acesso {
  estado = $state<EstadoAcesso | null>(null);
  erro = $state<string | null>(null);

  get perfil(): Perfil {
    return this.estado?.perfil ?? 'visitante';
  }

  pode(perfil: Perfil): boolean {
    return NIVEL[this.perfil] >= NIVEL[perfil];
  }

  #aplicar(estado: EstadoAcesso) {
    this.estado = estado;
    definirCsrf(estado.csrf);
  }

  async carregar() {
    try {
      this.#aplicar(await api.acesso());
      this.erro = null;
    } catch (e) {
      this.erro = (e as Error).message;
    }
  }

  async entrar(nome: string, senha: string) {
    this.#aplicar(await api.entrar(nome, senha));
  }

  async criarAdministrador(nome: string, senha: string) {
    this.#aplicar(await api.primeiroAdministrador(nome, senha));
  }

  /** Estado devolvido por outra rota (a primeira configuração já entra como administrador). */
  usar(estado: EstadoAcesso) {
    this.#aplicar(estado);
  }

  async sair() {
    try {
      await api.sair();
    } finally {
      await this.carregar();
    }
  }
}

export const acesso = new Acesso();
