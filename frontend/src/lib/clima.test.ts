// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import {
  descricaoVento,
  desatualizado,
  direcaoVento,
  faixaSemana,
  hojeNoFuso,
  nomeDia,
  tipoTempo,
} from './clima';
import type { TempoDia } from './tipos';

describe('meteorologia', () => {
  it('agrupa os códigos da OMM', () => {
    expect(tipoTempo(0)).toBe('limpo');
    expect(tipoTempo(2)).toBe('parcial');
    expect(tipoTempo(3)).toBe('nublado');
    expect(tipoTempo(45)).toBe('nevoeiro');
    expect(tipoTempo(53)).toBe('garoa');
    expect(tipoTempo(63)).toBe('chuva');
    expect(tipoTempo(81)).toBe('chuva');
    expect(tipoTempo(73)).toBe('neve');
    expect(tipoTempo(95)).toBe('trovoada');
    expect(tipoTempo(99)).toBe('trovoada');
    expect(tipoTempo(null)).toBe('nublado');
  });

  it('dá a direção do vento em português', () => {
    expect(direcaoVento(0)).toBe('N');
    expect(direcaoVento(72)).toBe('L');
    expect(direcaoVento(225)).toBe('SO');
    expect(direcaoVento(350)).toBe('N');
    expect(direcaoVento(-45)).toBe('NO');
    expect(direcaoVento(null)).toBe('—');
  });

  it('descreve a força do vento', () => {
    expect(descricaoVento(1)).toBe('calmo');
    expect(descricaoVento(4.7)).toBe('fraco');
    expect(descricaoVento(40)).toBe('forte');
    expect(descricaoVento(90)).toBe('tempestade');
  });

  it('marca dado velho', () => {
    const agora = new Date('2026-12-18T02:00:00Z');
    expect(desatualizado('2026-12-18T01:30:00Z', agora)).toBe(false);
    expect(desatualizado('2026-12-18T00:30:00Z', agora)).toBe(true);
    expect(desatualizado(null, agora)).toBe(true);
  });

  it('calcula a faixa da semana e o nome dos dias', () => {
    const dias = [
      { minima: 22.7, maxima: 25 },
      { minima: 21, maxima: 31.2 },
      { minima: null, maxima: null },
    ] as TempoDia[];
    expect(faixaSemana(dias)).toEqual({ min: 21, max: 31.2 });
    expect(faixaSemana([])).toBeNull();
    expect(nomeDia('2026-12-17', '2026-12-17')).toBe('Hoje');
    expect(nomeDia('2026-12-18', '2026-12-17')).toBe('Amanhã');
    expect(nomeDia('2026-12-19', '2026-12-17')).toBe('sáb 19');
    // 00:30 UTC do dia 18 ainda é dia 17 em São Paulo.
    expect(hojeNoFuso(new Date('2026-12-18T00:30:00Z'), 'America/Sao_Paulo')).toBe('2026-12-17');
  });
});
