// SPDX-License-Identifier: GPL-3.0-or-later
// Regras puras da lista de spots de DX (testadas no Vitest).

import type { ProcuradosDx, SpotDx } from './tipos';

export const MAXIMO_SPOTS = 200;

/** O mesmo spot (mesmo horário, indicativo e spotter) chega uma vez só. */
export function chaveSpot(s: Pick<SpotDx, 'hora' | 'indicativo' | 'spotter'>): string {
  return `${new Date(s.hora).getTime()}|${s.indicativo}|${s.spotter}`;
}

/** Junta spots novos no topo da lista, sem repetir e sem passar do máximo. */
export function mesclarSpots(lista: SpotDx[], novos: SpotDx[], maximo = MAXIMO_SPOTS): SpotDx[] {
  const vistos = new Set(lista.map(chaveSpot));
  const ineditos: SpotDx[] = [];
  for (const s of novos) {
    const chave = chaveSpot(s);
    if (vistos.has(chave)) continue;
    vistos.add(chave);
    ineditos.push(s);
  }
  return [...ineditos, ...lista].slice(0, maximo);
}

/** 14025 → "14.025,0" (kHz com separador de milhar, como no rádio). */
export function formatarKhz(khz: number): string {
  return khz.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
}

const CORES_FAIXA: Record<string, string> = {
  '160m': '#8d6e63',
  '80m': '#a78bfa',
  '60m': '#94a3b8',
  '40m': '#60a5fa',
  '30m': '#22d3ee',
  '20m': '#2fd4c4',
  '17m': '#3ddc84',
  '15m': '#a3e635',
  '12m': '#facc15',
  '10m': '#ffb347',
  '6m': '#f472b6',
  '2m': '#fb7185',
  '70cm': '#e879f9',
};

export function corFaixa(faixa: string | null): string {
  return (faixa && CORES_FAIXA[faixa]) || '#5c7089';
}

/** Quantos spots chegaram nos últimos `minutos`. */
export function contarRecentes(lista: SpotDx[], agora: Date, minutos = 60): number {
  const limite = agora.getTime() - minutos * 60_000;
  return lista.filter((s) => new Date(s.hora).getTime() >= limite).length;
}

export const FAIXAS_HF = ['160m', '80m', '60m', '40m', '30m', '20m', '17m', '15m', '12m', '10m', '6m', '2m'];
export const CONTINENTES = ['SA', 'NA', 'EU', 'AF', 'AS', 'OC', 'AN'] as const;
export const NOME_CONTINENTE: Record<string, string> = {
  SA: 'América do Sul',
  NA: 'América do Norte',
  EU: 'Europa',
  AF: 'África',
  AS: 'Ásia',
  OC: 'Oceania',
  AN: 'Antártida',
};

export type GrupoModo = 'CW' | 'FONIA' | 'DIGITAL';
export const GRUPOS_MODO: { id: GrupoModo; nome: string }[] = [
  { id: 'CW', nome: 'CW' },
  { id: 'FONIA', nome: 'Fonia' },
  { id: 'DIGITAL', nome: 'Digitais' },
];

export function grupoModo(modo: string | null | undefined): GrupoModo | null {
  if (!modo) return null;
  if (modo === 'CW') return 'CW';
  if (['SSB', 'FM', 'AM'].includes(modo)) return 'FONIA';
  return 'DIGITAL';
}

/** Listas vazias significam "todos". */
export interface FiltrosDx {
  faixas: string[];
  modos: GrupoModo[];
  continentes: string[];
  continentesSpotter: string[];
}

export const SEM_FILTRO: FiltrosDx = { faixas: [], modos: [], continentes: [], continentesSpotter: [] };

function passa(lista: readonly string[], valor: string | null | undefined): boolean {
  return lista.length === 0 || (valor != null && lista.includes(valor));
}

export function filtrarSpots(lista: SpotDx[], f: FiltrosDx): SpotDx[] {
  return lista.filter(
    (s) =>
      passa(f.faixas, s.faixa) &&
      passa(f.modos, grupoModo(s.modo)) &&
      passa(f.continentes, s.continente) &&
      passa(f.continentesSpotter, s.continente_spotter),
  );
}

export function filtrosAtivos(f: FiltrosDx): number {
  return [f.faixas, f.modos, f.continentes, f.continentesSpotter].filter((l) => l.length).length;
}

/** Liga ou desliga um valor numa lista de filtro. */
export function alternar<T>(lista: T[], valor: T): T[] {
  return lista.includes(valor) ? lista.filter((v) => v !== valor) : [...lista, valor];
}

/** Lê os filtros guardados, ignorando valores desconhecidos. */
export function lerFiltros(texto: string | null): FiltrosDx {
  try {
    const f = JSON.parse(texto ?? '{}');
    const so = <T extends string>(v: unknown, validos: readonly T[]): T[] =>
      Array.isArray(v) ? v.filter((x): x is T => validos.includes(x)) : [];
    return {
      faixas: so(f.faixas, FAIXAS_HF),
      modos: so(f.modos, ['CW', 'FONIA', 'DIGITAL'] as const),
      continentes: so(f.continentes, CONTINENTES),
      continentesSpotter: so(f.continentesSpotter, CONTINENTES),
    };
  } catch {
    return { ...SEM_FILTRO };
  }
}

/** PY2TESTE, PY2TESTE/P e CT/PY2TESTE são o mesmo operador. */
export function mesmoIndicativo(indicativo: string, meu: string): boolean {
  return indicativo.toUpperCase().split('/').includes(meu.toUpperCase());
}

export interface ResumoBanda {
  faixa: string;
  spots: number;
  ouvintes: number;
  melhorDb: number | null;
}

/** Por banda: quantos spots, quantos ouvintes diferentes e o melhor sinal. */
export function resumirOuvidos(lista: SpotDx[]): ResumoBanda[] {
  const porFaixa = new Map<string, { spots: number; ouvintes: Set<string>; melhor: number | null }>();
  for (const s of lista) {
    if (!s.faixa) continue;
    const r = porFaixa.get(s.faixa) ?? { spots: 0, ouvintes: new Set(), melhor: null };
    r.spots += 1;
    r.ouvintes.add(s.spotter);
    if (s.snr_db != null && (r.melhor == null || s.snr_db > r.melhor)) r.melhor = s.snr_db;
    porFaixa.set(s.faixa, r);
  }
  return FAIXAS_HF.filter((f) => porFaixa.has(f)).map((f) => {
    const r = porFaixa.get(f)!;
    return { faixa: f, spots: r.spots, ouvintes: r.ouvintes.size, melhorDb: r.melhor };
  });
}

/** Intensidade de 0 a 1 de uma célula do mapa de atividade (raiz quadrada: realça os poucos). */
export function intensidade(valor: number, maximo: number): number {
  return maximo > 0 ? Math.sqrt(valor / maximo) : 0;
}

export const SEM_PROCURADOS: ProcuradosDx = {
  indicativos: [],
  paises: [],
  faixas: [],
  incluir_skimmers: true,
  avisar_spotado: true,
  intervalo_min: 30,
};

/** O item da lista que casa com o indicativo: exato, portátil (K1ABC/P) ou prefixo (3Y0*). */
export function indicativoProcurado(indicativo: string, lista: string[]): string | null {
  const partes = indicativo.toUpperCase().split('/');
  for (const item of lista) {
    if (item.endsWith('*')) {
      const prefixo = item.slice(0, -1);
      if (partes.some((p) => p.startsWith(prefixo))) return item;
    } else if (partes.includes(item)) {
      return item;
    }
  }
  return null;
}

/**
 * Mesmas regras do backend (procurados.py) para destacar a linha: banda,
 * skimmer, indicativo e país. Devolve o motivo ou null.
 */
export function motivoProcurado(s: SpotDx, p: ProcuradosDx): string | null {
  if (p.faixas.length && (!s.faixa || !p.faixas.includes(s.faixa))) return null;
  if (s.skimmer && !p.incluir_skimmers) return null;
  const item = indicativoProcurado(s.indicativo, p.indicativos);
  if (item) return `indicativo ${item}`;
  const pais = s.pais?.toLocaleLowerCase('pt-BR');
  if (pais && p.paises.some((x) => x.toLocaleLowerCase('pt-BR') === pais)) return `país ${s.pais}`;
  return null;
}

/** Normaliza o que foi digitado: maiúsculas, sem espaços; null se não for um indicativo. */
export function limparIndicativo(texto: string): string | null {
  const v = texto.trim().toUpperCase();
  return /^[A-Z0-9/]{1,20}\*?$/.test(v) && v !== '*' ? v : null;
}

export interface PontoDx {
  indicativo: string;
  lat: number;
  lon: number;
  faixa: string | null;
  pais: string | null;
  procurado: boolean;
  hora: string;
}

/**
 * Pontos do mapa: um por indicativo (o spot mais novo), só os que têm posição
 * e chegaram nos últimos `minutos`. Os procurados vêm por último (desenhados por cima).
 */
export function pontosNoMapa(
  lista: SpotDx[],
  p: ProcuradosDx,
  agora: Date,
  minutos = 30,
): PontoDx[] {
  const limite = agora.getTime() - minutos * 60_000;
  const vistos = new Map<string, PontoDx>();
  for (const s of lista) {
    if (s.lat == null || s.lon == null) continue;
    if (new Date(s.hora).getTime() < limite) continue;
    const anterior = vistos.get(s.indicativo);
    if (anterior && anterior.hora >= s.hora) continue;
    vistos.set(s.indicativo, {
      indicativo: s.indicativo,
      lat: s.lat,
      lon: s.lon,
      faixa: s.faixa,
      pais: s.pais ?? null,
      procurado: motivoProcurado(s, p) != null,
      hora: s.hora,
    });
  }
  return [...vistos.values()].sort((a, b) => Number(a.procurado) - Number(b.procurado));
}
