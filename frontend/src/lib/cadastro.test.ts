// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import { aplicarCidade, deCadastro, formVazio, nomeFuso, paraCadastro, validar } from './cadastro';

const valido = {
  ...formVazio(),
  operador: 'Maria Souza',
  indicativo: 'pu1abc',
  cidade: 'Guarapari',
};

describe('cadastro da estação', () => {
  it('começa vazio, sem nome de ninguém', () => {
    const f = formVazio();
    expect([f.operador, f.indicativo, f.cidade, f.grid]).toEqual(['', '', '', '']);
  });

  it('exige operador, indicativo e cidade', () => {
    expect(Object.keys(validar(formVazio())).sort()).toEqual(['cidade', 'indicativo', 'operador']);
    expect(validar(valido)).toEqual({});
  });

  it('recusa indicativo com barra, grid e DMR ID inválidos', () => {
    expect(validar({ ...valido, indicativo: 'PU1ABC/P' }).indicativo).toBeDefined();
    expect(validar({ ...valido, grid: 'ZZ99' }).grid).toBeDefined();
    expect(validar({ ...valido, grid: 'gg99sh' }).grid).toBeUndefined();
    expect(validar({ ...valido, dmr: '1,5' }).dmr).toBeDefined();
  });

  it('converte para o servidor com indicativo em maiúsculas e vazios como null', () => {
    const c = paraCadastro({ ...valido, dmr: '7241234', classe: 'C' });
    expect(c).toMatchObject({
      indicativo: 'PU1ABC',
      estado: null,
      grid_locator: null,
      dmr_id: 7241234,
      classe_licenca: 'C',
    });
    expect(deCadastro(c)).toMatchObject({ indicativo: 'PU1ABC', dmr: '7241234', classe: 'C' });
  });

  it('a cidade da busca preenche localidade, fuso e grid', () => {
    const f = aplicarCidade(valido, {
      nome: 'Manaus',
      estado: 'Amazonas',
      pais: 'Brasil',
      latitude: -3.1,
      longitude: -60.02,
      fuso_horario: 'America/Manaus',
      grid_locator: 'FI96xv',
    });
    expect([f.cidade, f.estado, f.fuso, f.grid]).toEqual([
      'Manaus',
      'Amazonas',
      'America/Manaus',
      'FI96xv',
    ]);
    expect(nomeFuso(f.fuso)).toBe('Amazonas (UTC−4)');
    expect(nomeFuso('Europe/Lisbon')).toBe('Europe/Lisbon');
  });
});
