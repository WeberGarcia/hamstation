// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import {
  dentroDoHorario,
  duracao,
  emQuanto,
  esperaReconexao,
  hora,
  idade,
  percentual,
  qualidadeInternet,
} from './formato';

const base = new Date('2026-12-17T06:00:00Z');

describe('hora', () => {
  it('mostra UTC e o horário local da estação', () => {
    expect(hora(base)).toBe('06:00:00');
    expect(hora(base, 'America/Sao_Paulo')).toBe('03:00:00');
  });
});

describe('idade e duração', () => {
  it('escreve em português', () => {
    expect(idade(new Date(base.getTime() - 5000), base)).toBe('há 5 s');
    expect(idade(new Date(base.getTime() - 180000), base)).toBe('há 3 min');
    expect(idade(new Date(base.getTime() - 7200000), base)).toBe('há 2 h');
    expect(duracao(new Date(base.getTime() - (3 * 1440 + 4 * 60) * 60000), base)).toBe('3 d 4 h');
    expect(duracao(new Date(base.getTime() - 312 * 60000), base)).toBe('5 h 12 min');
  });

  it('nunca fica negativa com relógios desalinhados', () => {
    expect(idade(new Date(base.getTime() + 3000), base)).toBe('há 0 s');
  });
});

describe('percentual', () => {
  it('arredonda e trata ausência', () => {
    expect(percentual(42.6)).toBe('43%');
    expect(percentual(null)).toBe('—');
  });
});

describe('esperaReconexao', () => {
  it('cresce até o limite', () => {
    expect([0, 1, 2, 3].map((t) => esperaReconexao(t))).toEqual([1000, 2000, 4000, 8000]);
    expect(esperaReconexao(10)).toBe(30000);
  });
});

describe('emQuanto', () => {
  const agora = new Date('2026-12-17T12:00:00Z');
  it('conta o tempo até o próximo ciclo', () => {
    expect(emQuanto(new Date('2026-12-17T12:00:05Z'), agora)).toBe('em 5 s');
    expect(emQuanto(new Date('2026-12-17T12:03:00Z'), agora)).toBe('em 3 min');
    expect(emQuanto(new Date('2026-12-17T14:00:00Z'), agora)).toBe('em 2 h');
  });
  it('mostra "agora" quando o horário já passou', () => {
    expect(emQuanto(new Date('2026-12-17T11:59:00Z'), agora)).toBe('agora');
  });
});

describe('dentroDoHorario', () => {
  it('janela no mesmo dia', () => {
    expect(dentroDoHorario('14:00', '13:00', '17:00')).toBe(true);
    expect(dentroDoHorario('17:00', '13:00', '17:00')).toBe(false);
  });
  it('janela que atravessa a meia-noite', () => {
    expect(dentroDoHorario('23:10', '22:00', '06:00')).toBe(true);
    expect(dentroDoHorario('03:00', '22:00', '06:00')).toBe(true);
    expect(dentroDoHorario('06:00', '22:00', '06:00')).toBe(false);
    expect(dentroDoHorario('12:00', '22:00', '06:00')).toBe(false);
  });
  it('início igual ao fim nunca vale', () => {
    expect(dentroDoHorario('08:00', '08:00', '08:00')).toBe(false);
  });
});

describe('qualidadeInternet', () => {
  it('classifica pela latência', () => {
    expect(qualidadeInternet(20).texto).toBe('boa');
    expect(qualidadeInternet(120).texto).toBe('regular');
    expect(qualidadeInternet(600).texto).toBe('lenta');
    expect(qualidadeInternet(null)).toEqual({ texto: 'sem conexão', tom: 'perigo' });
  });
});
