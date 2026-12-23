// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import { BALIZAS, balizasNoAr } from './balizas';

describe('balizas NCDXF/IARU', () => {
  it('tem as 18 balizas com coordenadas', () => {
    expect(BALIZAS).toHaveLength(18);
    for (const b of BALIZAS) expect(b.coordenadas).not.toBeNull();
  });

  it('às 00:00:00 UTC o 4U1UN abre o ciclo em 14,100 MHz', () => {
    const agora = balizasNoAr(new Date('2026-12-17T00:00:00Z'));
    expect(agora.map((a) => a.baliza.indicativo)).toEqual(['4U1UN', 'YV5B', 'OA4B', 'LU4AA', 'CS3B']);
    expect(agora[0].restam).toBe(10);
    expect(agora[0].proxima.indicativo).toBe('VE8AT');
  });

  it('cada baliza passa para a frequência seguinte 10 s depois', () => {
    const agora = balizasNoAr(new Date('2026-12-17T17:03:14Z'));
    // 17:03:14 → 14 s no ciclo de 3 min → segunda vez (VE8AT em 14,100).
    expect(agora[0].baliza.indicativo).toBe('VE8AT');
    expect(agora[1].baliza.indicativo).toBe('4U1UN');
    expect(agora[0].restam).toBe(6);
  });
});
