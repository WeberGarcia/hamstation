// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import { desatualizado, lerIndiceA, lerKp, lerRaiosX, lerSfi, lerVento, tomEscala } from './solar';

describe('interpretação dos índices', () => {
  it('SFI', () => {
    expect(lerSfi(170).tom).toBe('ok');
    expect(lerSfi(95).tom).toBe('alerta');
    expect(lerSfi(70).tom).toBe('perigo');
    expect(lerSfi(null).tom).toBe('neutro');
  });
  it('Kp', () => {
    expect(lerKp(1.33).texto).toContain('calmo');
    expect(lerKp(4).tom).toBe('alerta');
    expect(lerKp(5.33).tom).toBe('perigo');
  });
  it('índice a', () => {
    expect([4, 12, 20, 40].map((a) => lerIndiceA(a).texto)).toEqual([
      'calmo',
      'instável',
      'ativo',
      'tempestade',
    ]);
  });
  it('raios X', () => {
    expect(lerRaiosX('B3.0').tom).toBe('ok');
    expect(lerRaiosX('C1.2').tom).toBe('alerta');
    expect(lerRaiosX('m5.1').tom).toBe('perigo');
    expect(lerRaiosX('X2').texto).toContain('apagão');
    expect(lerRaiosX(null).tom).toBe('neutro');
  });
  it('vento solar', () => {
    expect(lerVento(-2, 400).tom).toBe('ok');
    expect(lerVento(-6, 400).tom).toBe('alerta');
    expect(lerVento(3, 750).tom).toBe('perigo');
  });
  it('escalas', () => {
    expect([0, 1, 3, null].map(tomEscala)).toEqual(['ok', 'alerta', 'perigo', 'neutro']);
  });
  it('dado desatualizado depois de 3 ciclos', () => {
    const agora = new Date('2026-12-17T12:00:00Z');
    expect(desatualizado('2026-12-17T11:50:00Z', 300, agora)).toBe(false);
    expect(desatualizado('2026-12-17T11:40:00Z', 300, agora)).toBe(true);
    expect(desatualizado(undefined, 300, agora)).toBe(true);
  });
});
