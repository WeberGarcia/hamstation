// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import {
  acharCanal,
  chaveCanal,
  estadoServico,
  faixasDoModo,
  linhasDoPlano,
  paraCampo,
  paraHz,
  planosDe,
  resumoDetalhes,
  rotuloAcao,
  rotuloCanal,
  valorCampo,
} from './hotspot';
import type { CanalHotspot } from './tipos';

describe('paraHz', () => {
  it('aceita MHz com vírgula ou ponto e Hz', () => {
    expect(paraHz('438,8000')).toBe(438_800_000);
    expect(paraHz('145.6125')).toBe(145_612_500);
    expect(paraHz(' 438800000 ')).toBe(438_800_000);
    expect(paraHz('438,8 MHz')).toBe(438_800_000);
  });
  it('recusa texto inválido', () => {
    expect(paraHz('')).toBeNull();
    expect(paraHz('abc')).toBeNull();
    expect(paraHz('438,8,1')).toBeNull();
    expect(paraHz('-5')).toBeNull();
  });
  it('volta para o campo', () => {
    expect(paraCampo(438_800_000)).toBe('438,8000');
    expect(paraCampo(null)).toBe('');
  });
});

describe('textos', () => {
  it('ações e serviços em português', () => {
    expect(rotuloAcao('parada_rapida')).toBe('Parada rápida');
    expect(rotuloAcao('coisa_nova')).toBe('coisa nova');
    expect(estadoServico('active')).toBe('rodando');
    expect(estadoServico('xyz')).toBe('desconhecido');
  });
  it('detalhes da auditoria', () => {
    expect(resumoDetalhes({ rx_hz: 438_800_000, classe: 'A' })).toBe(
      'RX 438,8000 MHz · Classe A',
    );
    expect(resumoDetalhes(null)).toBe('');
    expect(valorCampo('indicativo', null)).toBe('—');
  });
});

describe('canais do plano da Anatel', () => {
  const canal = (
    modo: 'simplex' | 'duplex',
    faixa: string,
    n: number,
    rx: number,
    tx: number,
    plano: string,
  ): CanalHotspot => ({
    modo,
    faixa,
    n,
    rx_hz: rx,
    tx_hz: tx,
    plano,
    fonte: 'Ato 926/2024',
    nome: `${faixa} canal ${n}`,
  });
  const canais = [
    canal('simplex', '2 m', 1, 145_015_000, 145_015_000, '145,015'),
    canal('simplex', '70 cm', 1, 433_065_000, 433_065_000, '433,065'),
    canal('simplex', '70 cm', 2, 433_080_000, 433_080_000, '433,065'),
    canal('duplex', '2 m', 1, 144_610_000, 145_210_000, '144,61'),
    canal('duplex', '2 m', 1, 147_600_000, 147_000_000, '147,0'),
    canal('duplex', '70 cm', 8, 434_200_000, 439_200_000, '434,025'),
  ];

  it('lista as faixas de cada modo na ordem da tabela', () => {
    expect(faixasDoModo(canais, 'simplex')).toEqual(['2 m', '70 cm']);
    expect(faixasDoModo(canais, 'duplex')).toEqual(['2 m', '70 cm']);
  });

  it('agrupa os planos de 2 m', () => {
    expect(planosDe(canais, 'duplex', '2 m').map((p) => p.plano)).toEqual(['144,61', '147,0']);
  });

  it('acha o canal pelo par RX/TX', () => {
    expect(acharCanal(canais, 434_200_000, 439_200_000)?.n).toBe(8);
    expect(acharCanal(canais, 433_800_000, 438_800_000)).toBeUndefined();
    expect(chaveCanal(canais[5])).toBe('434200000-439200000');
  });

  it('escreve a opção do canal', () => {
    expect(rotuloCanal(canais[1])).toBe('Canal 1 · 433,0650');
    expect(rotuloCanal(canais[5])).toBe('Canal 8 · 434,2000 / 439,2000');
  });

  it('resume cada plano numa linha com o deslocamento', () => {
    const linhas = linhasDoPlano(canais);
    expect(linhas.map((l) => [l.modo, l.faixa, l.canais, l.deslocamento])).toEqual([
      ['simplex', '2 m', 1, null],
      ['simplex', '70 cm', 2, null],
      ['duplex', '2 m', 1, '+0,6000'],
      ['duplex', '2 m', 1, '−0,6000'],
      ['duplex', '70 cm', 1, '+5,0000'],
    ]);
    expect(linhas[1].rx).toBe('433,0650 a 433,0800');
  });
});
