// SPDX-License-Identifier: GPL-3.0-or-later
// Bipes curtos gerados no navegador (Web Audio), sem arquivos de som.

import type { NivelAlerta } from './tipos';

let contexto: AudioContext | null = null;

/** Toca 1 bipe (informação), 2 (atenção) ou 3 mais agudos (perigo). */
export function tocarAlerta(nivel: NivelAlerta) {
  try {
    contexto ??= new AudioContext();
  } catch {
    return; // navegador sem áudio
  }
  const ctx = contexto;
  const bipes = nivel === 'perigo' ? 3 : nivel === 'atencao' ? 2 : 1;
  const frequencia = nivel === 'perigo' ? 1320 : 880;
  for (let i = 0; i < bipes; i++) {
    const inicio = ctx.currentTime + i * 0.22;
    const osc = ctx.createOscillator();
    const ganho = ctx.createGain();
    osc.frequency.value = frequencia;
    ganho.gain.setValueAtTime(0.0001, inicio);
    ganho.gain.exponentialRampToValueAtTime(0.2, inicio + 0.02);
    ganho.gain.exponentialRampToValueAtTime(0.0001, inicio + 0.16);
    osc.connect(ganho).connect(ctx.destination);
    osc.start(inicio);
    osc.stop(inicio + 0.18);
  }
}
