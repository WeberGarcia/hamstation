// SPDX-License-Identifier: GPL-3.0-or-later
/** Funções puras da página Satélites (gráfico polar, contagem, Doppler). */

const PONTOS = ['N', 'NE', 'L', 'SE', 'S', 'SO', 'O', 'NO'];

export function pontoCardeal(azimute: number): string {
  return PONTOS[Math.round((((azimute % 360) + 360) % 360) / 45) % 8];
}

/**
 * Coordenadas no gráfico polar: centro = zênite (90°), borda = horizonte (0°),
 * norte para cima e leste à direita, como olhando o céu de baixo para cima
 * com a bússola no chão.
 */
export function polar(azimute: number, elevacao: number, raio: number): { x: number; y: number } {
  const r = (raio * (90 - Math.max(0, Math.min(90, elevacao)))) / 90;
  const a = (azimute * Math.PI) / 180;
  return { x: r * Math.sin(a), y: -r * Math.cos(a) };
}

/** "em 12 min", "em 1 h 05", "agora" ou "terminou". */
export function contagem(aos: string, los: string, agora: number): string {
  const ini = Date.parse(aos);
  const fim = Date.parse(los);
  if (agora >= fim) return 'terminou';
  if (agora >= ini) return 'agora';
  const min = Math.ceil((ini - agora) / 60_000);
  if (min < 60) return `em ${min} min`;
  const h = Math.floor(min / 60);
  return `em ${h} h ${String(min % 60).padStart(2, '0')}`;
}

/** Desvio Doppler (Hz) na frequência dada; positivo quando o satélite se aproxima. */
export function doppler(frequenciaHz: number, velocidadeRadialKmS: number): number {
  return (-frequenciaHz * velocidadeRadialKmS) / 299_792.458;
}

export function formatarDoppler(hz: number): string {
  const khz = hz / 1000;
  const sinal = khz > 0 ? '+' : khz < 0 ? '−' : '';
  return `${sinal}${Math.abs(khz).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} kHz`;
}

export function duracao(segundos: number): string {
  const m = Math.floor(segundos / 60);
  if (m >= 60) return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')}`;
  const s = segundos % 60;
  return `${m}:${String(s).padStart(2, '0')}`;
}

const RAIO_TERRA_KM = 6371;

/** Raio (graus de arco) da área da Terra que vê o satélite acima do horizonte. */
export function alcanceGraus(altitudeKm: number): number {
  return (Math.acos(RAIO_TERRA_KM / (RAIO_TERRA_KM + Math.max(0, altitudeKm))) * 180) / Math.PI;
}

/** Frequência a ouvir: a de descida com o Doppler (sobe quando o satélite se aproxima). */
export function rxCorrigida(hz: number, velocidadeRadialKmS: number): number {
  return hz + doppler(hz, velocidadeRadialKmS);
}

/** Frequência a transmitir para o satélite receber na frequência nominal de subida. */
export function txCorrigida(hz: number, velocidadeRadialKmS: number): number {
  return hz - doppler(hz, velocidadeRadialKmS);
}

/** "436,7950" (MHz com 4 casas: passo de 100 Hz). */
export function mhz(hz: number): string {
  return (hz / 1e6).toLocaleString('pt-BR', {
    minimumFractionDigits: 4,
    maximumFractionDigits: 4,
  });
}

/** Frequência central de uma faixa (transponder) ou o próprio canal. */
export function centro(min: number, max: number | null): number {
  return max && max > min ? (min + max) / 2 : min;
}
