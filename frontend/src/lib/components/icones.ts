// SPDX-License-Identifier: GPL-3.0-or-later
// Ícones próprios do HamStation Hub: traço de 2 px numa grade de 24×24.

export const ICONES = {
  menu: 'M4 6h16M4 12h16M4 18h16',
  fechar: 'M6 6l12 12M18 6L6 18',
  painel: 'M4 4h7v9H4zM13 4h7v5h-7zM13 11h7v9h-7zM4 15h7v5H4z',
  propagacao: 'M12 3v2M12 19v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M3 12h2M19 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8',
  dx: 'M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18',
  mmdvm: 'M5 9h14v10H5zM8 9V5M16 9V5M8 13h2M8 16h8M14 13h2',
  redes: 'M12 5a2 2 0 1 0 0 4a2 2 0 1 0 0-4M5 15a2 2 0 1 0 0 4a2 2 0 1 0 0-4M19 15a2 2 0 1 0 0 4a2 2 0 1 0 0-4M11 8.5L6 15.5M13 8.5l5 7M7 17h10',
  satelites: 'M9 9l6 6M7 11l4-4 6 6-4 4zM4 4l4 4M16 16l4 4M15 4a5 5 0 0 1 5 5',
  aprs: 'M12 21s-7-6.5-7-11a7 7 0 0 1 14 0c0 4.5-7 11-7 11zM12 7a3 3 0 1 0 0 6a3 3 0 1 0 0-6',
  repetidoras: 'M12 10v11M8 21h8M9 7a4 4 0 0 1 6 0M6.5 4.5a8 8 0 0 1 11 0M12 8a2 2 0 1 0 0 4a2 2 0 1 0 0-4',
  clima: 'M7 18h10a4 4 0 0 0 0-8a6 6 0 0 0-11.5 2A3 3 0 0 0 7 18zM10 21l1-2M14 21l1-2',
  alertas: 'M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 20a2 2 0 0 0 4 0',
  configuracoes: 'M4 6h9M17 6h3M15 4v4M4 12h3M11 12h9M9 10v4M4 18h11M19 18h1M17 16v4',
  voltar: 'M15 5l-7 7 7 7',
  fontes: 'M12 4c4.4 0 8 1.3 8 3s-3.6 3-8 3-8-1.3-8-3 3.6-3 8-3M4 7v10c0 1.7 3.6 3 8 3s8-1.3 8-3V7M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3',
  sol: 'M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4',
  lua: 'M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z',
  auto: 'M12 3a9 9 0 1 0 0 18zM12 3a9 9 0 0 1 0 18',
  descanso: 'M12 4a8 8 0 1 0 0 16a8 8 0 1 0 0-16M12 8v4l3 2',
  brilho: 'M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6M12 3v2M12 19v2M5 12H3M21 12h-2',
} as const;

export type NomeIcone = keyof typeof ICONES;
