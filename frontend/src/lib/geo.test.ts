// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import { caminhoLongo, distanciaKm, locatorParaCoordenadas, pontoCardeal, rumo } from './geo';

describe('grid locator', () => {
  it('converte quadrado e subquadrado para o centro', () => {
    expect(locatorParaCoordenadas('GG87')).toEqual({ lat: -22.5, lon: -43 });
    const jc = locatorParaCoordenadas('gg87jc')!;
    expect(jc.lat).toBeCloseTo(-22.896, 2);
    expect(jc.lon).toBeCloseTo(-43.208, 2);
  });

  it('recusa locator inválido ou vazio', () => {
    expect(locatorParaCoordenadas('ZZ99')).toBeNull();
    expect(locatorParaCoordenadas('')).toBeNull();
    expect(locatorParaCoordenadas(null)).toBeNull();
  });
});

describe('círculo máximo', () => {
  const londres = { lat: 51.5074, lon: -0.1278 };
  const paris = { lat: 48.8566, lon: 2.3522 };

  it('distância e rumo de Londres a Paris', () => {
    expect(distanciaKm(londres, paris)).toBeCloseTo(343.5, 0);
    expect(rumo(londres, paris)).toBeCloseTo(148.1, 0);
    expect(pontoCardeal(rumo(londres, paris))).toBe('SE');
  });

  it('caminho longo completa a volta e aponta para o lado oposto', () => {
    const longo = caminhoLongo(londres, paris);
    expect(longo.km + distanciaKm(londres, paris)).toBeCloseTo(40030, -1);
    expect(longo.rumo).toBeCloseTo(328.1, 0);
  });
});
