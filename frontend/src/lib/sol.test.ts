// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import { alturaSol, janelasCinza, passagens, periodo, pontoSubsolar } from './sol';

describe('posição do Sol', () => {
  it('fica no Trópico de Câncer no solstício de junho', () => {
    expect(pontoSubsolar(new Date('2026-06-21T12:00:00Z')).lat).toBeCloseTo(23.44, 1);
  });

  it('fica sobre o equador no equinócio de março', () => {
    expect(Math.abs(pontoSubsolar(new Date('2026-03-20T14:46:00Z')).lat)).toBeLessThan(0.05);
  });

  it('considera a equação do tempo (fevereiro: Sol atrasado ~14 min)', () => {
    expect(pontoSubsolar(new Date('2026-02-11T12:00:00Z')).lon).toBeCloseTo(3.55, 0);
  });

  it('a pino no ponto subsolar e abaixo do horizonte do outro lado', () => {
    const sol = pontoSubsolar(new Date('2026-12-17T15:00:00Z'));
    expect(alturaSol(sol.lat, sol.lon, sol)).toBeCloseTo(90, 5);
    expect(alturaSol(-sol.lat, sol.lon + 180, sol)).toBeCloseTo(-90, 5);
  });

  it('separa dia, linha cinza e noite', () => {
    expect(periodo(10)).toBe('dia');
    expect(periodo(-3)).toBe('linha-cinza');
    expect(periodo(-10)).toBe('noite');
  });
});

describe('nascer e pôr do Sol', () => {
  it('Rio de Janeiro em 17/12/2026: ~05h03 e ~18h36 (horário de Brasília)', () => {
    const [nascer, por] = passagens(-22.9, -43.2, new Date('2026-12-17T03:00:00Z'));
    expect(nascer.tipo).toBe('nascer');
    expect(por.tipo).toBe('por');
    const minutos = (d: Date) => d.getUTCHours() * 60 + d.getUTCMinutes();
    expect(Math.abs(minutos(nascer.quando) - (8 * 60 + 3))).toBeLessThanOrEqual(6);
    expect(Math.abs(minutos(por.quando) - (21 * 60 + 36))).toBeLessThanOrEqual(6);
  });

  it('não há nascer nem pôr no verão polar', () => {
    expect(passagens(-80, 0, new Date('2026-12-17T00:00:00Z'))).toEqual([]);
  });
});

describe('janelas de linha cinza', () => {
  it('no Rio: ~25 min antes do nascer e depois do pôr', () => {
    const janelas = janelasCinza(-22.9, -43.2, new Date('2026-12-17T03:00:00Z'));
    expect(janelas.map((j) => j.momento)).toEqual(['manhã', 'tarde']);
    for (const j of janelas) {
      const minutos = (j.fim.getTime() - j.inicio.getTime()) / 60_000;
      expect(minutos).toBeGreaterThan(20);
      expect(minutos).toBeLessThan(30);
    }
  });

  it('mostra a janela em andamento', () => {
    const janelas = janelasCinza(-22.9, -43.2, new Date('2026-12-17T21:45:00Z'));
    expect(janelas[0].momento).toBe('tarde');
    expect(janelas[0].inicio.getTime()).toBeLessThan(new Date('2026-12-17T21:45:00Z').getTime());
  });
});
