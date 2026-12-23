// SPDX-License-Identifier: GPL-3.0-or-later
// Preparação do histórico para os gráficos (entrega 3b): períodos, classes
// dos raios X e alinhamento das séries no mesmo eixo de tempo.

import type { Tom } from './solar';

export interface Periodo {
  id: string;
  rotulo: string;
  horas: number;
}

export const PERIODOS: Periodo[] = [
  { id: '24h', rotulo: '24 h', horas: 24 },
  { id: '3d', rotulo: '3 dias', horas: 72 },
  { id: '7d', rotulo: '7 dias', horas: 168 },
  { id: '30d', rotulo: '30 dias', horas: 720 },
];

/** Séries diárias (fluxo solar e manchas) pedem pelo menos 30 dias para fazer sentido. */
export const HORAS_MINIMAS_DIARIAS = 720;

export type Pontos = [number, number][];
/** Formato do uPlot: primeiro o eixo de tempo, depois uma lista por série. */
export type Alinhados = [number[], ...(number | null)[][]];

/** Junta séries com horários diferentes num só eixo de tempo (null onde falta valor). */
export function alinhar(...series: Pontos[]): Alinhados {
  const tempos = [...new Set(series.flatMap((s) => s.map(([t]) => t)))].sort((a, b) => a - b);
  const indice = new Map(tempos.map((t, i) => [t, i]));
  const valores = series.map((s) => {
    const linha: (number | null)[] = new Array(tempos.length).fill(null);
    for (const [t, v] of s) linha[indice.get(t)!] = v;
    return linha;
  });
  return [tempos, ...valores];
}

/** Tom de cada barra do Kp, igual ao do cartão (G1 a partir de 5). */
export function tomKp(kp: number): Tom {
  if (kp >= 5) return 'perigo';
  if (kp >= 4) return 'alerta';
  return 'ok';
}

/** Separa o Kp em três séries (calmo, ativo, tempestade) para colorir as barras. */
export function kpPorTom(pontos: Pontos): Alinhados {
  const tempos = pontos.map(([t]) => t);
  const so = (tom: Tom) => pontos.map(([, v]) => (tomKp(v) === tom ? v : null));
  return [tempos, so('ok'), so('alerta'), so('perigo')];
}

const CLASSES: [string, number][] = [
  ['X', 1e-4],
  ['M', 1e-5],
  ['C', 1e-6],
  ['B', 1e-7],
  ['A', 1e-8],
];

/** Classe GOES a partir do fluxo em W/m² (por exemplo, 3,4e-7 vira B3.4). */
export function classeRaiosX(fluxo: number | null | undefined): string {
  if (fluxo == null || !(fluxo > 0)) return '—';
  for (const [letra, base] of CLASSES) {
    if (fluxo >= base) return `${letra}${(fluxo / base).toFixed(1)}`;
  }
  return `A${(fluxo / 1e-8).toFixed(1)}`;
}

/** Faixas de classe para as linhas de referência do gráfico de raios X. */
export const LIMITES_RAIOSX = CLASSES.map(([letra, base]) => ({ letra, fluxo: base }));

/** Último valor de uma série, ou null. */
export function ultimo(pontos: Pontos | undefined): [number, number] | null {
  return pontos && pontos.length ? pontos[pontos.length - 1] : null;
}

const MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto',
  'setembro', 'outubro', 'novembro', 'dezembro'];
const DIAS = ['domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado'];

/** Nomes em português para as datas dos eixos do uPlot. */
export const NOMES_DATAS = {
  MMMM: MESES,
  MMM: MESES.map((m) => m.slice(0, 3)),
  WWWW: DIAS,
  WWW: DIAS.map((d) => d.slice(0, 3)),
};

/** Horário UTC curto para a leitura do cursor: "17/12 04:05 UTC". */
export function horarioUtc(segundos: number): string {
  const iso = new Date(segundos * 1000).toISOString();
  return `${iso.slice(8, 10)}/${iso.slice(5, 7)} ${iso.slice(11, 16)} UTC`;
}
