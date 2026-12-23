// SPDX-License-Identifier: GPL-3.0-or-later
// Condição das bandas (N0NBH) e absorção da região D (DRAP), em português.

import type { CondicaoBanda } from './tipos';
import type { Tom } from './solar';

/** "80m-40m" vira "80 e 40 m". */
export function nomeFaixa(faixa: string): string {
  const m = /^(\d+)m-(\d+)m$/.exec(faixa);
  return m ? `${m[1]} e ${m[2]} m` : faixa;
}

export function tomCondicao(c: CondicaoBanda): Tom {
  if (c === 'boa') return 'ok';
  if (c === 'regular') return 'alerta';
  if (c === 'ruim') return 'perigo';
  return 'neutro';
}

export function rotuloCondicao(c: CondicaoBanda): string {
  return c ?? 'sem dado';
}

/** Dia das 6 h às 18 h no horário local da estação (o N0NBH usa dia e noite genéricos). */
export function ehDia(agora: Date): boolean {
  const h = agora.getHours();
  return h >= 6 && h < 18;
}

const VHF: Record<string, string> = {
  'vhf-aurora|northern_hemi': 'Aurora em VHF · hemisfério norte',
  'E-Skip|europe': 'E esporádica 2 m · Europa',
  'E-Skip|north_america': 'E esporádica 2 m · América do Norte',
  'E-Skip|europe_6m': 'E esporádica 6 m · Europa',
  'E-Skip|europe_4m': 'E esporádica 4 m · Europa',
};

export function nomeVhf(fenomeno: string | null, local: string | null): string {
  return VHF[`${fenomeno}|${local}`] ?? [fenomeno, local].filter(Boolean).join(' · ');
}

/** Leitura do DRAP: até que frequência a absorção atrapalha no local da estação. */
export function lerDrap(mhz: number | null | undefined): { tom: Tom; texto: string } {
  if (mhz == null) return { tom: 'neutro', texto: 'sem dado no seu local' };
  if (mhz <= 0) return { tom: 'ok', texto: 'sem absorção extra em HF' };
  if (mhz < 5) return { tom: 'alerta', texto: `160 e 80 m prejudicados (até ${mhz.toFixed(1)} MHz)` };
  if (mhz < 15)
    return { tom: 'perigo', texto: `bandas baixas fechadas; absorção até ${mhz.toFixed(1)} MHz` };
  return { tom: 'perigo', texto: `apagão de HF até ${mhz.toFixed(1)} MHz` };
}

const MENSAGENS: Record<string, string> = {
  'Normal X-ray Background': 'raios X no nível normal',
  'Normal Proton Background': 'prótons no nível normal',
};

/** Mensagens do NOAA: as conhecidas em português, as outras como vieram (em inglês). */
export function traduzirMensagem(texto: string | null | undefined): string | null {
  if (!texto) return null;
  return MENSAGENS[texto] ?? `${texto} (NOAA)`;
}
