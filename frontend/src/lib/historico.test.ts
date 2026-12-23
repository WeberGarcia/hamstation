// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import { alinhar, classeRaiosX, horarioUtc, kpPorTom, tomKp, ultimo } from './historico';

describe('histórico', () => {
  it('alinha séries com horários diferentes no mesmo eixo', () => {
    const [t, a, b] = alinhar(
      [
        [10, 1],
        [20, 2],
      ],
      [
        [15, 5],
        [20, 6],
      ],
    );
    expect(t).toEqual([10, 15, 20]);
    expect(a).toEqual([1, null, 2]);
    expect(b).toEqual([null, 5, 6]);
  });

  it('separa o Kp por tom, como nos cartões', () => {
    expect([tomKp(3.67), tomKp(4), tomKp(5)]).toEqual(['ok', 'alerta', 'perigo']);
    const [t, ok, alerta, perigo] = kpPorTom([
      [1, 2],
      [2, 4.33],
      [3, 6.33],
    ]);
    expect(t).toEqual([1, 2, 3]);
    expect(ok).toEqual([2, null, null]);
    expect(alerta).toEqual([null, 4.33, null]);
    expect(perigo).toEqual([null, null, 6.33]);
  });

  it('converte o fluxo de raios X na classe GOES', () => {
    expect(classeRaiosX(3.4e-7)).toBe('B3.4');
    expect(classeRaiosX(1.2e-6)).toBe('C1.2');
    expect(classeRaiosX(2.5e-5)).toBe('M2.5');
    expect(classeRaiosX(1.1e-3)).toBe('X11.0');
    expect(classeRaiosX(5e-9)).toBe('A0.5');
    expect(classeRaiosX(null)).toBe('—');
  });

  it('mostra horários em UTC e pega o último ponto', () => {
    expect(horarioUtc(Date.UTC(2026, 11, 17, 4, 5) / 1000)).toBe('17/12 04:05 UTC');
    expect(ultimo([])).toBeNull();
    expect(
      ultimo([
        [1, 2],
        [3, 4],
      ]),
    ).toEqual([3, 4]);
  });
});
