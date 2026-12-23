// SPDX-License-Identifier: GPL-3.0-or-later
// Formulário do cadastro da estação: primeira configuração e edição (R13, R5).

import type { CadastroEstacao, Cidade } from './tipos';

export interface FormEstacao {
  operador: string;
  indicativo: string;
  classe: '' | 'A' | 'B' | 'C';
  cidade: string;
  estado: string;
  pais: string;
  fuso: string;
  grid: string;
  dmr: string;
}

/** Fusos do Brasil mais usados; outro fuso vindo da busca de cidade também é aceito. */
export const FUSOS: { id: string; nome: string }[] = [
  { id: 'America/Sao_Paulo', nome: 'Brasília (UTC−3)' },
  { id: 'America/Noronha', nome: 'Fernando de Noronha (UTC−2)' },
  { id: 'America/Manaus', nome: 'Amazonas (UTC−4)' },
  { id: 'America/Cuiaba', nome: 'Mato Grosso (UTC−4)' },
  { id: 'America/Campo_Grande', nome: 'Mato Grosso do Sul (UTC−4)' },
  { id: 'America/Porto_Velho', nome: 'Rondônia (UTC−4)' },
  { id: 'America/Boa_Vista', nome: 'Roraima (UTC−4)' },
  { id: 'America/Rio_Branco', nome: 'Acre (UTC−5)' },
];

export function formVazio(): FormEstacao {
  return {
    operador: '',
    indicativo: '',
    classe: '',
    cidade: '',
    estado: '',
    pais: 'Brasil',
    fuso: 'America/Sao_Paulo',
    grid: '',
    dmr: '',
  };
}

export function deCadastro(c: CadastroEstacao): FormEstacao {
  const classe = c.classe_licenca;
  return {
    operador: c.operador ?? '',
    indicativo: c.indicativo ?? '',
    classe: classe === 'A' || classe === 'B' || classe === 'C' ? classe : '',
    cidade: c.cidade ?? '',
    estado: c.estado ?? '',
    pais: c.pais || 'Brasil',
    fuso: c.fuso_horario || 'America/Sao_Paulo',
    grid: c.grid_locator ?? '',
    dmr: c.dmr_id ? String(c.dmr_id) : '',
  };
}

const vazio = (s: string) => (s.trim() === '' ? null : s.trim());

export function paraCadastro(f: FormEstacao): CadastroEstacao {
  return {
    operador: vazio(f.operador),
    indicativo: vazio(f.indicativo)?.toUpperCase() ?? null,
    classe_licenca: f.classe || null,
    cidade: vazio(f.cidade),
    estado: vazio(f.estado),
    pais: f.pais.trim() || 'Brasil',
    fuso_horario: f.fuso,
    grid_locator: vazio(f.grid),
    dmr_id: f.dmr.trim() ? Number(f.dmr.trim()) : null,
  };
}

/** Preenche a localidade, o fuso e o grid com a cidade escolhida na busca. */
export function aplicarCidade(f: FormEstacao, c: Cidade): FormEstacao {
  return {
    ...f,
    cidade: c.nome,
    estado: c.estado ?? '',
    pais: c.pais ?? f.pais,
    fuso: c.fuso_horario ?? f.fuso,
    grid: c.grid_locator,
  };
}

export type Erros = Partial<Record<keyof FormEstacao, string>>;

/** Mesmas regras do servidor, para avisar antes de enviar. */
export function validar(f: FormEstacao): Erros {
  const erros: Erros = {};
  if (f.operador.trim().length < 2) erros.operador = 'Informe o nome do operador.';
  const indicativo = f.indicativo.trim();
  if (indicativo.length < 3 || indicativo.length > 10 || !/^[A-Za-z0-9]+$/.test(indicativo)) {
    erros.indicativo = 'Indicativo com 3 a 10 letras e números, sem barra.';
  }
  if (f.cidade.trim().length < 2) erros.cidade = 'Informe a cidade.';
  if (f.grid.trim() && !/^[A-Ra-r]{2}\d{2}([A-Xa-x]{2})?$/.test(f.grid.trim())) {
    erros.grid = 'Grid locator como GG87 ou GG87jc.';
  }
  if (f.dmr.trim()) {
    const n = Number(f.dmr.trim());
    if (!Number.isInteger(n) || n < 1 || n > 99_999_999) erros.dmr = 'DMR ID de 1 a 99999999.';
  }
  return erros;
}

/** Nome do fuso para mostrar: o da lista, ou o próprio identificador. */
export function nomeFuso(id: string): string {
  return FUSOS.find((f) => f.id === id)?.nome ?? id;
}
