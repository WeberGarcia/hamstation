// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import {
  alcanceGraus,
  centro,
  contagem,
  doppler,
  duracao,
  formatarDoppler,
  mhz,
  polar,
  pontoCardeal,
  rxCorrigida,
  txCorrigida,
} from './satelites';

describe('satélites', () => {
  it('pontos cardeais em português', () => {
    expect(pontoCardeal(0)).toBe('N');
    expect(pontoCardeal(90)).toBe('L');
    expect(pontoCardeal(225)).toBe('SO');
    expect(pontoCardeal(359)).toBe('N');
    expect(pontoCardeal(-90)).toBe('O');
  });

  it('gráfico polar: zênite no centro, norte em cima, leste à direita', () => {
    expect(polar(0, 90, 100)).toEqual({ x: 0, y: -0 });
    const norte = polar(0, 0, 100);
    expect(norte.x).toBeCloseTo(0);
    expect(norte.y).toBeCloseTo(-100);
    const leste = polar(90, 45, 100);
    expect(leste.x).toBeCloseTo(50);
    expect(leste.y).toBeCloseTo(0);
    expect(polar(180, -10, 100).y).toBeCloseTo(100);
  });

  it('contagem até a passagem', () => {
    const t = Date.parse('2026-12-18T01:00:00Z');
    expect(contagem('2026-12-18T01:11:30Z', '2026-12-18T01:20:00Z', t)).toBe('em 12 min');
    expect(contagem('2026-12-18T02:05:00Z', '2026-12-18T02:15:00Z', t)).toBe('em 1 h 05');
    expect(contagem('2026-12-18T00:55:00Z', '2026-12-18T01:05:00Z', t)).toBe('agora');
    expect(contagem('2026-12-18T00:40:00Z', '2026-12-18T00:50:00Z', t)).toBe('terminou');
  });

  it('Doppler: aproximando sobe a frequência', () => {
    expect(doppler(145_800_000, -7)).toBeCloseTo(3404.4, 0);
    expect(formatarDoppler(3404.4)).toBe('+3,4 kHz');
    expect(formatarDoppler(-9876)).toBe('−9,9 kHz');
    expect(duracao(605)).toBe('10:05');
    expect(duracao(4611)).toBe('1 h 16');
  });

  it('frequências corrigidas pelo Doppler', () => {
    // Aproximando a 7 km/s: ouve-se acima da nominal e transmite-se abaixo.
    expect(rxCorrigida(436_795_000, -7)).toBeCloseTo(436_805_199, -1);
    expect(txCorrigida(145_850_000, -7)).toBeCloseTo(145_846_595, -1);
    expect(mhz(436_795_000)).toBe('436,7950');
    expect(centro(145_935_000, 145_995_000)).toBe(145_965_000);
    expect(centro(145_850_000, null)).toBe(145_850_000);
  });

  it('alcance da ISS a 420 km é de uns 20 graus', () => {
    expect(alcanceGraus(420)).toBeCloseTo(20.3, 0);
    expect(alcanceGraus(0)).toBe(0);
  });
});
