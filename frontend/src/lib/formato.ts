// SPDX-License-Identifier: GPL-3.0-or-later
// Formatação de horários e números em português do Brasil.

export function hora(data: Date, fuso = 'UTC'): string {
  return new Intl.DateTimeFormat('pt-BR', {
    timeZone: fuso,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23',
  }).format(data);
}

export function dataCurta(data: Date, fuso = 'UTC'): string {
  return new Intl.DateTimeFormat('pt-BR', {
    timeZone: fuso,
    weekday: 'short',
    day: '2-digit',
    month: 'short',
  })
    .format(data)
    .replace(/\./g, '');
}

export function percentual(valor: number | null | undefined): string {
  return valor == null ? '—' : `${Math.round(valor)}%`;
}

/** "há 5 s", "há 3 min", "há 2 h" a partir de dois instantes. */
export function idade(desde: Date, agora: Date): string {
  const s = Math.max(0, Math.round((agora.getTime() - desde.getTime()) / 1000));
  if (s < 60) return `há ${s} s`;
  const min = Math.floor(s / 60);
  if (min < 60) return `há ${min} min`;
  return `há ${Math.floor(min / 60)} h`;
}

/** "3 d 4 h", "5 h 12 min" ou "8 min" desde um instante. */
export function duracao(desde: Date, agora: Date): string {
  const min = Math.max(0, Math.floor((agora.getTime() - desde.getTime()) / 60000));
  const d = Math.floor(min / 1440);
  const h = Math.floor((min % 1440) / 60);
  const m = min % 60;
  if (d > 0) return `${d} d ${h} h`;
  if (h > 0) return `${h} h ${m} min`;
  return `${m} min`;
}

/** Espera antes de reconectar: 1, 2, 4, 8... até o limite, em milissegundos. */
export function esperaReconexao(tentativa: number, limite = 30000): number {
  return Math.min(1000 * 2 ** tentativa, limite);
}

/** "em 5 s", "em 3 min", "agora" até um instante futuro. */
export function emQuanto(ate: Date, agora: Date): string {
  const s = Math.round((ate.getTime() - agora.getTime()) / 1000);
  if (s <= 0) return 'agora';
  if (s < 60) return `em ${s} s`;
  const min = Math.floor(s / 60);
  if (min < 60) return `em ${min} min`;
  return `em ${Math.floor(min / 60)} h`;
}

/** "HH:MM" dentro da janela [inicio, fim), que pode atravessar a meia-noite. */
export function dentroDoHorario(agora: string, inicio: string, fim: string): boolean {
  if (inicio === fim) return false;
  if (inicio < fim) return agora >= inicio && agora < fim;
  return agora >= inicio || agora < fim;
}

/** Qualidade da internet pela latência do teste de conexão. */
export function qualidadeInternet(
  latenciaMs: number | null | undefined,
): { texto: string; tom: 'ok' | 'alerta' | 'perigo' } {
  if (latenciaMs == null) return { texto: 'sem conexão', tom: 'perigo' };
  if (latenciaMs < 80) return { texto: 'boa', tom: 'ok' };
  if (latenciaMs < 250) return { texto: 'regular', tom: 'alerta' };
  return { texto: 'lenta', tom: 'perigo' };
}
