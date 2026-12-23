// SPDX-License-Identifier: GPL-3.0-or-later
// Posição do Sol e linha cinza, calculadas na própria estação (sem internet).
// Fórmulas simplificadas do Almanaque Náutico (precisão de cerca de 0,01°,
// muito mais que o necessário para o mapa e para os horários em minutos).

const RAD = Math.PI / 180;
const DIA_MS = 86_400_000;

/** Altura do Sol no nascer e no pôr (refração e raio do disco). */
export const ALTURA_HORIZONTE = -0.833;
/** Fim do crepúsculo civil: a linha cinza vai do pôr do Sol até aqui. */
export const ALTURA_CREPUSCULO = -6;

export interface PontoSubsolar {
  lat: number;
  lon: number;
}

function normalizar(graus: number): number {
  return ((((graus + 180) % 360) + 360) % 360) - 180;
}

/** Ponto da Terra onde o Sol está a pino nesse instante. */
export function pontoSubsolar(quando: Date): PontoSubsolar {
  const d = (quando.getTime() - Date.UTC(2000, 0, 1, 12)) / DIA_MS;
  const g = (357.529 + 0.98560028 * d) * RAD;
  const q = 280.459 + 0.98564736 * d;
  const l = (q + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g)) * RAD;
  const e = (23.439 - 0.00000036 * d) * RAD;
  const ra = Math.atan2(Math.cos(e) * Math.sin(l), Math.cos(l)) / RAD;
  const dec = Math.asin(Math.sin(e) * Math.sin(l)) / RAD;
  // Equação do tempo em graus: diferença entre o Sol médio e o verdadeiro.
  const eqt = normalizar(q - ra);
  const horasUtc = (quando.getTime() % DIA_MS) / 3_600_000;
  return { lat: dec, lon: normalizar(-15 * (horasUtc - 12) - eqt) };
}

/** Altura do Sol acima do horizonte (graus) vista de lat/lon. */
export function alturaSol(lat: number, lon: number, sol: PontoSubsolar): number {
  const h = (lon - sol.lon) * RAD;
  const s =
    Math.sin(lat * RAD) * Math.sin(sol.lat * RAD) +
    Math.cos(lat * RAD) * Math.cos(sol.lat * RAD) * Math.cos(h);
  return Math.asin(Math.max(-1, Math.min(1, s))) / RAD;
}

export type Periodo = 'dia' | 'linha-cinza' | 'noite';

export function periodo(altura: number): Periodo {
  if (altura > ALTURA_HORIZONTE) return 'dia';
  if (altura >= ALTURA_CREPUSCULO) return 'linha-cinza';
  return 'noite';
}

export interface Passagem {
  tipo: 'nascer' | 'por';
  quando: Date;
}

/**
 * Momentos em que o Sol cruza a `altura` nas próximas `horas` (por padrão,
 * nascer e pôr), procurando de minuto em minuto e interpolando. Perto dos
 * polos pode não haver nenhum.
 */
export function passagens(
  lat: number,
  lon: number,
  desde: Date,
  horas = 24,
  altura = ALTURA_HORIZONTE,
): Passagem[] {
  const resultado: Passagem[] = [];
  const passo = 60_000;
  let t0 = desde.getTime();
  let a0 = alturaSol(lat, lon, pontoSubsolar(desde)) - altura;
  for (let t = t0 + passo; t <= desde.getTime() + horas * 3_600_000; t += passo) {
    const a = alturaSol(lat, lon, pontoSubsolar(new Date(t))) - altura;
    if ((a0 <= 0 && a > 0) || (a0 > 0 && a <= 0)) {
      const frac = a0 / (a0 - a);
      resultado.push({
        tipo: a > 0 ? 'nascer' : 'por',
        quando: new Date(Math.round(t0 + frac * passo)),
      });
    }
    t0 = t;
    a0 = a;
  }
  return resultado;
}

export interface JanelaCinza {
  inicio: Date;
  fim: Date;
  momento: 'manhã' | 'tarde';
}

/**
 * Próximas janelas de linha cinza no local: do fim do crepúsculo civil até
 * o nascer (manhã) e do pôr até o fim do crepúsculo (tarde). A janela em
 * andamento também aparece.
 */
export function janelasCinza(lat: number, lon: number, agora: Date, horas = 24): JanelaCinza[] {
  const antes = new Date(agora.getTime() - 3_600_000);
  const sol = passagens(lat, lon, antes, horas + 1);
  const crepusculo = passagens(lat, lon, antes, horas + 2, ALTURA_CREPUSCULO);
  const janelas: JanelaCinza[] = [];
  for (const p of sol) {
    if (p.tipo === 'nascer') {
      const inicio = [...crepusculo].reverse().find((c) => c.tipo === 'nascer' && c.quando < p.quando);
      if (inicio) janelas.push({ inicio: inicio.quando, fim: p.quando, momento: 'manhã' });
    } else {
      const fim = crepusculo.find((c) => c.tipo === 'por' && c.quando > p.quando);
      if (fim) janelas.push({ inicio: p.quando, fim: fim.quando, momento: 'tarde' });
    }
  }
  return janelas.filter((j) => j.fim > agora);
}
