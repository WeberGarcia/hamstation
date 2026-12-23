// SPDX-License-Identifier: GPL-3.0-or-later
// Preferências da tela, guardadas no próprio navegador (cada tela pode ter as suas).

import { dentroDoHorario } from './formato';

export type Tema = 'escuro' | 'claro' | 'automatico';
export type ModoNoturno = 'desligado' | 'ligado' | 'horario';
/** Teclado na tela: automático = no modo quiosque ou em tela só de toque. */
export type TecladoTela = 'automatico' | 'sempre' | 'nunca';

const CHAVE = 'hamstation.preferencias';

export interface DadosPreferencias {
  tema: Tema;
  noturno: ModoNoturno;
  noturnoInicio: string;
  noturnoFim: string;
  /** Minutos sem toque até o descanso de tela; 0 desliga. */
  descansoMin: number;
  /** Escurecimento por software (%), usado quando a tela não tem controle de brilho. */
  brilhoSoftware: number;
  tecladoTela: TecladoTela;
}

const PADRAO: DadosPreferencias = {
  tema: 'escuro',
  noturno: 'desligado',
  noturnoInicio: '22:00',
  noturnoFim: '06:00',
  descansoMin: 0,
  brilhoSoftware: 100,
  tecladoTela: 'automatico',
};

function ler(): DadosPreferencias {
  try {
    return { ...PADRAO, ...JSON.parse(localStorage.getItem(CHAVE) ?? '{}') };
  } catch {
    return { ...PADRAO };
  }
}

function horaLocal(agora: Date): string {
  return `${String(agora.getHours()).padStart(2, '0')}:${String(agora.getMinutes()).padStart(2, '0')}`;
}

class Preferencias {
  tema = $state<Tema>(PADRAO.tema);
  noturno = $state<ModoNoturno>(PADRAO.noturno);
  noturnoInicio = $state(PADRAO.noturnoInicio);
  noturnoFim = $state(PADRAO.noturnoFim);
  descansoMin = $state(PADRAO.descansoMin);
  brilhoSoftware = $state(PADRAO.brilhoSoftware);
  tecladoTela = $state<TecladoTela>(PADRAO.tecladoTela);
  /** Modo noturno em vigor agora (ligado à mão ou pelo horário). */
  noturnoAtivo = $state(false);

  #consulta = matchMedia('(prefers-color-scheme: light)');

  iniciar() {
    this.#carregar(ler());
    this.#consulta.addEventListener('change', () => this.#aplicar());
    // O modo noturno por horário é reavaliado a cada 30 s.
    setInterval(() => this.#aplicar(), 30000);
  }

  definir(parcial: Partial<DadosPreferencias>) {
    const dados = { ...ler(), ...parcial };
    localStorage.setItem(CHAVE, JSON.stringify(dados));
    this.#carregar(dados);
  }

  definirTema(tema: Tema) {
    this.definir({ tema });
  }

  restaurar() {
    localStorage.removeItem(CHAVE);
    this.#carregar({ ...PADRAO });
  }

  /** Tema efetivamente em uso, resolvendo o "automático". */
  get temaAtivo(): 'escuro' | 'claro' {
    if (this.tema === 'automatico') return this.#consulta.matches ? 'claro' : 'escuro';
    return this.tema;
  }

  #carregar(d: DadosPreferencias) {
    this.tema = d.tema;
    this.noturno = d.noturno;
    this.noturnoInicio = d.noturnoInicio;
    this.noturnoFim = d.noturnoFim;
    this.descansoMin = d.descansoMin;
    this.brilhoSoftware = d.brilhoSoftware;
    this.tecladoTela = d.tecladoTela;
    this.#aplicar();
  }

  #aplicar() {
    const raiz = document.documentElement;
    raiz.dataset.tema = this.temaAtivo;
    this.noturnoAtivo =
      this.noturno === 'ligado' ||
      (this.noturno === 'horario' &&
        dentroDoHorario(horaLocal(new Date()), this.noturnoInicio, this.noturnoFim));
    if (this.noturnoAtivo) raiz.dataset.noturno = 'sim';
    else delete raiz.dataset.noturno;
    raiz.style.setProperty('--brilho-software', String(this.brilhoSoftware / 100));
    if (this.brilhoSoftware < 100) raiz.dataset.escurecido = 'sim';
    else delete raiz.dataset.escurecido;
  }
}

export const preferencias = new Preferencias();
