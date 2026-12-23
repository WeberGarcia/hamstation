// SPDX-License-Identifier: GPL-3.0-or-later
// Regras puras da página de meteorologia (testadas no Vitest).

import type { TempoDia } from './tipos';

export type TipoTempo =
  | 'limpo'
  | 'parcial'
  | 'nublado'
  | 'nevoeiro'
  | 'garoa'
  | 'chuva'
  | 'trovoada'
  | 'neve';

/** Agrupa os códigos de tempo da OMM nos desenhos da tela. */
export function tipoTempo(codigo: number | null | undefined): TipoTempo {
  if (codigo == null) return 'nublado';
  if (codigo === 0) return 'limpo';
  if (codigo === 1 || codigo === 2) return 'parcial';
  if (codigo === 3) return 'nublado';
  if (codigo === 45 || codigo === 48) return 'nevoeiro';
  if (codigo >= 51 && codigo <= 57) return 'garoa';
  if ((codigo >= 71 && codigo <= 77) || codigo === 85 || codigo === 86) return 'neve';
  if (codigo >= 95) return 'trovoada';
  return 'chuva';
}

const PONTOS_VENTO = ['N', 'NE', 'L', 'SE', 'S', 'SO', 'O', 'NO'];

/** De onde o vento vem, em pontos cardeais em português (72° → "L"). */
export function direcaoVento(graus: number | null | undefined): string {
  if (graus == null) return '—';
  return PONTOS_VENTO[Math.round((((graus % 360) + 360) % 360) / 45) % 8];
}

/** Escala de Beaufort resumida, para dar sentido ao número do vento. */
export function descricaoVento(kmh: number | null | undefined): string {
  if (kmh == null) return '—';
  if (kmh < 2) return 'calmo';
  if (kmh < 12) return 'fraco';
  if (kmh < 29) return 'moderado';
  if (kmh < 50) return 'forte';
  if (kmh < 75) return 'muito forte';
  return 'tempestade';
}

/** Dado mais velho que isto (a estação atualiza a cada 15 min) aparece como desatualizado. */
export const LIMITE_DESATUALIZADO_MIN = 60;

export function desatualizado(iso: string | null | undefined, agora: Date): boolean {
  if (!iso) return true;
  return agora.getTime() - new Date(iso).getTime() > LIMITE_DESATUALIZADO_MIN * 60_000;
}

/** Faixa de temperatura da semana, para desenhar as barras de mínima e máxima. */
export function faixaSemana(dias: TempoDia[]): { min: number; max: number } | null {
  const valores = dias.flatMap((d) => [d.minima, d.maxima]).filter((v): v is number => v != null);
  if (!valores.length) return null;
  return { min: Math.min(...valores), max: Math.max(...valores) };
}

/** Nome curto do dia: "Hoje", "Amanhã" ou "sex 19". `data` é AAAA-MM-DD no fuso da estação. */
export function nomeDia(data: string, hoje: string): string {
  if (data === hoje) return 'Hoje';
  const [a, m, d] = data.split('-').map(Number);
  const dia = new Date(Date.UTC(a, m - 1, d));
  const [ha, hm, hd] = hoje.split('-').map(Number);
  const diferenca = Math.round((dia.getTime() - Date.UTC(ha, hm - 1, hd)) / 86_400_000);
  if (diferenca === 1) return 'Amanhã';
  const semana = new Intl.DateTimeFormat('pt-BR', { weekday: 'short', timeZone: 'UTC' })
    .format(dia)
    .replace('.', '');
  return `${semana} ${d}`;
}

/** Data de hoje (AAAA-MM-DD) no fuso da estação. */
export function hojeNoFuso(agora: Date, fuso: string): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: fuso }).format(agora);
}
