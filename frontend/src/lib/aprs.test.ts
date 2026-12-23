// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import { aneis, distancia, raioMapa, rotulosLivres, simbolo } from './aprs';

describe('APRS', () => {
  it('dá nome e categoria aos símbolos das duas tabelas', () => {
    expect(simbolo('/', '>')).toEqual({ nome: 'Carro', categoria: 'veiculo' });
    expect(simbolo('/', '_')).toEqual({ nome: 'Estação meteorológica', categoria: 'clima' });
    expect(simbolo('\\', '#')).toEqual({ nome: 'Digipeater', categoria: 'digi' });
    // Sobreposição (letra ou número no lugar da tabela) usa a alternativa.
    expect(simbolo('S', '#').categoria).toBe('digi');
    expect(simbolo('/', 'r').categoria).toBe('repetidora');
    expect(simbolo('/', '~')).toEqual({ nome: 'Estação', categoria: 'outro' });
    // Hotspots MMDVM (Pi-Star, WPSD) usam símbolos variados; o comentário diz o que são.
    expect(simbolo('W', 'i', '70cm MMDVM Voice (DMR) 433.05000MHz')).toEqual({
      nome: 'Hotspot/repetidora MMDVM',
      categoria: 'repetidora',
    });
  });

  it('formata distância e rumo', () => {
    expect(distancia(3.62, 270)).toBe('3,6 km O');
    expect(distancia(123.4, 45)).toBe('123 km NE');
    expect(distancia(null, null)).toBe('—');
  });

  it('desenha anéis em distâncias redondas até o raio', () => {
    expect(aneis(100)).toEqual([25, 50, 75, 100]);
    expect(aneis(25)).toEqual([5, 10, 15, 20, 25]);
    expect(aneis(500)).toEqual([100, 200, 300, 400, 500]);
  });

  it('aproxima o mapa até a estação mais distante, sem passar do filtro', () => {
    expect(raioMapa(100, [3.6, 11, null])).toBe(25);
    expect(raioMapa(100, [95])).toBe(100);
    expect(raioMapa(50, [])).toBe(5);
    expect(raioMapa(300, [250])).toBe(300);
  });

  it('esconde rótulos que encostariam em outro', () => {
    expect(rotulosLivres([{ x: 0, y: 0 }, { x: 10, y: 3 }, { x: 0, y: 20 }])).toEqual([
      true,
      false,
      true,
    ]);
  });
});
