// SPDX-License-Identifier: GPL-3.0-or-later
// Interpretação dos índices solares para o radioamador, em linguagem simples.

export type Tom = 'ok' | 'alerta' | 'perigo' | 'neutro';

export interface Leitura {
  tom: Tom;
  texto: string;
}

/** Fluxo solar em 10,7 cm: quanto maior, melhores as bandas altas (20 a 10 m). */
export function lerSfi(sfi: number | null | undefined): Leitura {
  if (sfi == null) return { tom: 'neutro', texto: 'sem dado' };
  if (sfi >= 150) return { tom: 'ok', texto: 'excelente para 15, 12 e 10 m' };
  if (sfi >= 110) return { tom: 'ok', texto: 'bom para as bandas altas' };
  if (sfi >= 85) return { tom: 'alerta', texto: 'moderado; bandas altas irregulares' };
  return { tom: 'perigo', texto: 'baixo; prefira 40, 30 e 20 m' };
}

/** Índice Kp: atividade geomagnética (0 a 9). */
export function lerKp(kp: number | null | undefined): Leitura {
  if (kp == null) return { tom: 'neutro', texto: 'sem dado' };
  if (kp >= 7) return { tom: 'perigo', texto: 'tempestade forte; HF muito prejudicado' };
  if (kp >= 5) return { tom: 'perigo', texto: 'tempestade geomagnética' };
  if (kp >= 4) return { tom: 'alerta', texto: 'ativo; ruído e desvanecimento' };
  if (kp >= 3) return { tom: 'ok', texto: 'instável, mas bom' };
  return { tom: 'ok', texto: 'calmo; ótimo para DX' };
}

/** Índice a (equivalente linear do Kp no período de 3 h). */
export function lerIndiceA(a: number | null | undefined): Leitura {
  if (a == null) return { tom: 'neutro', texto: 'sem dado' };
  if (a >= 30) return { tom: 'perigo', texto: 'tempestade' };
  if (a >= 16) return { tom: 'alerta', texto: 'ativo' };
  if (a >= 8) return { tom: 'ok', texto: 'instável' };
  return { tom: 'ok', texto: 'calmo' };
}

/** Classe dos raios X: A e B calmos; C, M e X indicam erupções. */
export function lerRaiosX(classe: string | null | undefined): Leitura {
  const letra = classe?.trim().charAt(0).toUpperCase();
  if (!letra) return { tom: 'neutro', texto: 'sem dado' };
  if (letra === 'X') return { tom: 'perigo', texto: 'erupção forte; apagão de rádio no lado iluminado' };
  if (letra === 'M') return { tom: 'perigo', texto: 'erupção; possível apagão de HF no lado iluminado' };
  if (letra === 'C') return { tom: 'alerta', texto: 'atividade moderada' };
  return { tom: 'ok', texto: 'Sol calmo' };
}

/** Bz negativo e vento rápido favorecem tempestades geomagnéticas. */
export function lerVento(bz: number | null | undefined, velocidade: number | null | undefined): Leitura {
  if (bz == null && velocidade == null) return { tom: 'neutro', texto: 'sem dado' };
  if ((bz ?? 0) <= -10 || (velocidade ?? 0) >= 700)
    return { tom: 'perigo', texto: 'condições para tempestade' };
  if ((bz ?? 0) <= -5 || (velocidade ?? 0) >= 550)
    return { tom: 'alerta', texto: 'Bz negativo ou vento rápido' };
  return { tom: 'ok', texto: 'tranquilo' };
}

/** Escala NOAA de 0 a 5: 0 nada, 1 e 2 menor/moderado, 3 ou mais forte. */
export function tomEscala(nivel: number | null | undefined): Tom {
  if (nivel == null) return 'neutro';
  if (nivel >= 3) return 'perigo';
  if (nivel >= 1) return 'alerta';
  return 'ok';
}

/** Um dado fica "desatualizado" se não chegou nada novo em 3 ciclos da fonte. */
export function desatualizado(obtidoEm: string | undefined, intervaloS: number, agora: Date): boolean {
  if (!obtidoEm) return true;
  return agora.getTime() - new Date(obtidoEm).getTime() > intervaloS * 3000;
}
