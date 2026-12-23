// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import {
  SEM_FILTRO,
  SEM_PROCURADOS,
  indicativoProcurado,
  limparIndicativo,
  motivoProcurado,
  pontosNoMapa,
  alternar,
  chaveSpot,
  contarRecentes,
  corFaixa,
  filtrarSpots,
  filtrosAtivos,
  formatarKhz,
  grupoModo,
  lerFiltros,
  intensidade,
  mesclarSpots,
  mesmoIndicativo,
  resumirOuvidos,
} from './dx';
import type { SpotDx } from './tipos';

function spot(indicativo: string, hora: string, spotter = 'PY1XX'): SpotDx {
  return {
    hora,
    khz: 14025,
    indicativo,
    spotter,
    comentario: '',
    faixa: '20m',
    modo: 'CW',
    modo_estimado: false,
    locator_spotter: null,
  };
}

describe('lista de spots', () => {
  it('a chave ignora o formato do horário', () => {
    expect(chaveSpot(spot('K1ABC', '2026-12-17T17:34:00Z'))).toBe(
      chaveSpot(spot('K1ABC', '2026-12-17T17:34:00+00:00')),
    );
  });

  it('novos vão para o topo, sem repetir, até o máximo', () => {
    const lista = [spot('K1ABC', '2026-12-17T17:34:00Z')];
    const novos = [
      spot('PY2ABC', '2026-12-17T17:40:00Z'),
      spot('K1ABC', '2026-12-17T17:34:00+00:00'),
      spot('K1ABC', '2026-12-17T17:34:00Z', 'W3LPL'),
    ];
    const r = mesclarSpots(lista, novos, 3);
    expect(r.map((s) => `${s.indicativo}/${s.spotter}`)).toEqual([
      'PY2ABC/PY1XX',
      'K1ABC/W3LPL',
      'K1ABC/PY1XX',
    ]);
    expect(mesclarSpots(r, [spot('JA1ABC', '2026-12-17T17:41:00Z')], 3)).toHaveLength(3);
  });

  it('formata kHz e conta os recentes', () => {
    expect(formatarKhz(14025)).toBe('14.025,0');
    expect(formatarKhz(7074.5)).toBe('7.074,5');
    const agora = new Date('2026-12-17T18:00:00Z');
    const lista = [spot('A1A', '2026-12-17T17:30:00Z'), spot('B1B', '2026-12-17T16:30:00Z')];
    expect(contarRecentes(lista, agora)).toBe(1);
    expect(corFaixa(null)).toBe('#5c7089');
    expect(corFaixa('20m')).not.toBe(corFaixa('40m'));
  });
});

describe('filtros', () => {
  const lista: SpotDx[] = [
    { ...spot('K1ABC', '2026-12-17T17:34:00Z'), continente: 'NA', continente_spotter: 'SA' },
    {
      ...spot('JA1ABC', '2026-12-17T17:35:00Z'),
      faixa: '15m',
      modo: 'FT8',
      continente: 'AS',
      continente_spotter: 'NA',
    },
    { ...spot('PY2ABC', '2026-12-17T17:36:00Z'), modo: 'SSB', continente: 'SA' },
    { ...spot('X1X', '2026-12-17T17:37:00Z'), faixa: null, modo: null },
  ];
  const nomes = (l: SpotDx[]) => l.map((s) => s.indicativo);

  it('sem filtro passa tudo', () => {
    expect(filtrarSpots(lista, SEM_FILTRO)).toHaveLength(4);
    expect(filtrosAtivos(SEM_FILTRO)).toBe(0);
  });

  it('combina banda, modo e continentes', () => {
    expect(nomes(filtrarSpots(lista, { ...SEM_FILTRO, faixas: ['20m'] }))).toEqual(['K1ABC', 'PY2ABC']);
    expect(nomes(filtrarSpots(lista, { ...SEM_FILTRO, modos: ['DIGITAL'] }))).toEqual(['JA1ABC']);
    expect(nomes(filtrarSpots(lista, { ...SEM_FILTRO, modos: ['FONIA', 'CW'] }))).toEqual([
      'K1ABC',
      'PY2ABC',
    ]);
    const f = { ...SEM_FILTRO, continentes: ['NA', 'AS'], continentesSpotter: ['SA'] };
    expect(nomes(filtrarSpots(lista, f))).toEqual(['K1ABC']);
    expect(filtrosAtivos(f)).toBe(2);
  });

  it('agrupa os modos', () => {
    expect([grupoModo('CW'), grupoModo('AM'), grupoModo('RTTY'), grupoModo(null)]).toEqual([
      'CW',
      'FONIA',
      'DIGITAL',
      null,
    ]);
  });

  it('alterna valores e lê só filtros válidos', () => {
    expect(alternar(['20m'], '40m')).toEqual(['20m', '40m']);
    expect(alternar(['20m', '40m'], '20m')).toEqual(['40m']);
    expect(lerFiltros('{"faixas":["20m","99m"],"modos":["CW","x"],"continentes":"EU"}')).toEqual({
      faixas: ['20m'],
      modos: ['CW'],
      continentes: [],
      continentesSpotter: [],
    });
    expect(lerFiltros('nada')).toEqual(SEM_FILTRO);
  });
});

describe('quem me ouviu e atividade', () => {
  it('reconhece o próprio indicativo com prefixo e sufixo', () => {
    expect(mesmoIndicativo('PY2TESTE/P', 'py2teste')).toBe(true);
    expect(mesmoIndicativo('CT/PY2TESTE', 'PY2TESTE')).toBe(true);
    expect(mesmoIndicativo('PY2TESTEX', 'PY2TESTE')).toBe(false);
  });

  it('resume por banda com ouvintes distintos e melhor sinal', () => {
    const lista: SpotDx[] = [
      { ...spot('PY2TESTE', '2026-12-17T17:34:00Z', 'DL1XX'), snr_db: 12 },
      { ...spot('PY2TESTE', '2026-12-17T17:36:00Z', 'DL1XX'), snr_db: 18 },
      { ...spot('PY2TESTE', '2026-12-17T17:37:00Z', 'K3XX'), snr_db: null },
      { ...spot('PY2TESTE', '2026-12-17T17:38:00Z', 'K3XX'), faixa: '40m', snr_db: -3 },
    ];
    expect(resumirOuvidos(lista)).toEqual([
      { faixa: '40m', spots: 1, ouvintes: 1, melhorDb: -3 },
      { faixa: '20m', spots: 3, ouvintes: 2, melhorDb: 18 },
    ]);
  });

  it('intensidade realça valores pequenos e trata o zero', () => {
    expect(intensidade(0, 0)).toBe(0);
    expect(intensidade(25, 100)).toBe(0.5);
    expect(intensidade(100, 100)).toBe(1);
  });
});

describe('procurados', () => {
  const spot = (x: Partial<SpotDx>): SpotDx => ({
    hora: '2026-12-17T17:40:00Z',
    khz: 14025,
    indicativo: 'K1ABC',
    spotter: 'PY1XX',
    comentario: '',
    faixa: '20m',
    modo: 'CW',
    modo_estimado: false,
    locator_spotter: null,
    pais: 'United States',
    lat: 37.5,
    lon: -91.7,
    ...x,
  });

  it('casa indicativo exato, portátil e prefixo', () => {
    expect(indicativoProcurado('K1ABC/P', ['K1ABC'])).toBe('K1ABC');
    expect(indicativoProcurado('VP8/3Y0J', ['3Y0*'])).toBe('3Y0*');
    expect(indicativoProcurado('HK1ABC', ['K1*'])).toBeNull();
    expect(indicativoProcurado('K1ABCD', ['K1ABC'])).toBeNull();
  });

  it('aplica banda, skimmer e país como o backend', () => {
    const p = { ...SEM_PROCURADOS, paises: ['united states'], faixas: ['20m'] };
    expect(motivoProcurado(spot({}), p)).toBe('país United States');
    expect(motivoProcurado(spot({ faixa: '40m' }), p)).toBeNull();
    expect(motivoProcurado(spot({ skimmer: true }), { ...p, incluir_skimmers: false })).toBeNull();
    expect(motivoProcurado(spot({}), SEM_PROCURADOS)).toBeNull();
  });

  it('limpa o indicativo digitado', () => {
    expect(limparIndicativo(' 3y0* ')).toBe('3Y0*');
    expect(limparIndicativo('K1 ABC')).toBeNull();
    expect(limparIndicativo('*')).toBeNull();
  });

  it('um ponto por indicativo, recente, com os procurados por cima', () => {
    const agora = new Date('2026-12-17T17:45:00Z');
    const lista = [
      spot({ hora: '2026-12-17T17:44:00Z', faixa: '15m' }),
      spot({ hora: '2026-12-17T17:40:00Z' }),
      spot({ indicativo: 'JA1XYZ', pais: 'Japan', lat: 36.4, lon: 138.4 }),
      spot({ indicativo: 'OLD1', hora: '2026-12-17T16:00:00Z' }),
      spot({ indicativo: 'SEMPOS', lat: null, lon: null }),
    ];
    const pontos = pontosNoMapa(lista, { ...SEM_PROCURADOS, indicativos: ['K1ABC'] }, agora);
    expect(pontos.map((p) => p.indicativo)).toEqual(['JA1XYZ', 'K1ABC']);
    expect(pontos[1].faixa).toBe('15m');
    expect(pontos[1].procurado).toBe(true);
  });
});
