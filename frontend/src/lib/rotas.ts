// SPDX-License-Identifier: GPL-3.0-or-later
// Módulos do menu principal (seção 18 do Prompt Mestre).

import type { NomeIcone } from './components/icones';

export interface Rota {
  id: string;
  titulo: string;
  icone: NomeIcone;
  descricao: string;
  /** Módulo previsto, ainda não disponível. */
  emBreve?: boolean;
  /** Páginas auxiliares que não aparecem na grade do menu. */
  oculta?: boolean;
}

export const ROTAS: Rota[] = [
  { id: 'painel', titulo: 'Painel', icone: 'painel', descricao: 'Resumo da estação' },
  {
    id: 'propagacao',
    titulo: 'Propagação',
    icone: 'propagacao',
    descricao: 'Sol, índices Kp e SFI, MUF, linha cinza e condição das bandas',
  },
  {
    id: 'dx',
    titulo: 'DX Monitor',
    icone: 'dx',
    descricao: 'DX Cluster e Reverse Beacon Network, com filtros e alertas',
  },
  {
    id: 'mmdvm',
    titulo: 'MMDVM',
    icone: 'mmdvm',
    descricao: 'Hotspot duplex: DMR, YSF, P25, NXDN e D-STAR, com qualidade de cada QSO',
  },
  {
    id: 'redes',
    titulo: 'Redes Digitais',
    icone: 'redes',
    descricao: 'Quem está falando agora na BrandMeister',
  },
  {
    id: 'satelites',
    titulo: 'Satélites',
    icone: 'satelites',
    descricao: 'Próximas passagens, elevação, azimute e Doppler',
  },
  {
    id: 'aprs',
    titulo: 'APRS',
    icone: 'aprs',
    descricao: 'Estações próximas no mapa, somente leitura',
  },
  {
    id: 'repetidoras',
    titulo: 'Repetidoras',
    icone: 'repetidoras',
    emBreve: true,
    descricao: 'Repetidoras brasileiras ordenadas pela distância',
  },
  {
    id: 'clima',
    titulo: 'Meteorologia',
    icone: 'clima',
    descricao: 'Tempo local, alertas do INMET e proteção da estação',
  },
  {
    id: 'alertas',
    titulo: 'Alertas',
    icone: 'alertas',
    descricao: 'Central e histórico de alertas',
  },
  {
    id: 'configuracoes',
    titulo: 'Configurações',
    icone: 'configuracoes',
    descricao: 'Dados da estação, preferências da tela e serviços externos',
  },
  {
    id: 'fontes',
    titulo: 'Fontes de dados',
    icone: 'fontes',
    descricao: 'Estado de cada serviço e sensor usado pela estação',
    oculta: true,
  },
];

export const ROTAS_MENU = ROTAS.filter((r) => !r.oculta);

export const ROTA_INICIAL = ROTAS[0];

export function rotaPorId(id: string): Rota {
  return ROTAS.find((r) => r.id === id) ?? ROTA_INICIAL;
}
