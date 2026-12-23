// SPDX-License-Identifier: GPL-3.0-or-later
// Textos da liberação do TX, dos serviços e da auditoria do hotspot (Fase 6b/6c).

import { mhz } from './mmdvm';
import type { CanalHotspot } from './tipos';

/** "438,8000", "438.8" ou "438800000" → Hz. Devolve null se não for um número válido. */
export function paraHz(texto: string): number | null {
  const limpo = texto.trim().replace(/\s|MHz/gi, '').replace(',', '.');
  if (!/^\d+(\.\d+)?$/.test(limpo)) return null;
  const valor = Number(limpo);
  // Acima de 10 mil, já veio em Hz; abaixo, em MHz.
  const hz = valor >= 10_000 ? valor : valor * 1e6;
  return Math.round(hz);
}

/** Hz → texto para o campo do formulário ("438,8000"). */
export function paraCampo(hz: number | null | undefined): string {
  return hz ? mhz(hz) : '';
}

const ACOES: Record<string, string> = {
  login: 'Entrada',
  logout: 'Saída',
  criar_administrador: 'Criação do administrador',
  configurar_estacao: 'Primeira configuração da estação',
  editar_estacao: 'Cadastro da estação editado',
  criar_usuario: 'Criação de usuário',
  desativar_usuario: 'Usuário desativado',
  validar_faixas: 'Tabela de faixas validada',
  preparar_transmissao: 'Mudança do TX conferida',
  liberar_transmissao: 'TX liberado',
  bloquear_transmissao: 'TX bloqueado',
  parada_rapida: 'Parada rápida',
  iniciar_hotspot: 'Hotspot iniciado',
};

export function rotuloAcao(acao: string): string {
  return ACOES[acao] ?? acao.replaceAll('_', ' ');
}

const RESULTADOS: Record<string, string> = { ok: 'feito', recusado: 'recusado', erro: 'erro' };

export function rotuloResultado(resultado: string): string {
  return RESULTADOS[resultado] ?? resultado;
}

const CAMPOS: Record<string, string> = {
  indicativo: 'Indicativo',
  classe: 'Classe',
  rx_hz: 'RX',
  tx_hz: 'TX',
  versao_faixas: 'Tabela',
  campos: 'Campos',
  nome: 'Usuário',
  perfil: 'Perfil',
};

export function rotuloCampo(campo: string): string {
  return CAMPOS[campo] ?? campo;
}

export function valorCampo(campo: string, valor: unknown): string {
  if (valor === null || valor === undefined || valor === '') return '—';
  if (campo.endsWith('_hz') && typeof valor === 'number') return `${mhz(valor)} MHz`;
  return String(valor);
}

/** Detalhes da auditoria numa linha: "RX 438,8000 MHz · TX 438,8000 MHz · Classe A". */
export function resumoDetalhes(detalhes: Record<string, unknown> | null): string {
  if (!detalhes) return '';
  return Object.entries(detalhes)
    .map(([campo, valor]) => `${rotuloCampo(campo)} ${valorCampo(campo, valor)}`)
    .join(' · ');
}

const ESTADOS: Record<string, string> = {
  active: 'rodando',
  activating: 'iniciando',
  reloading: 'recarregando',
  deactivating: 'parando',
  inactive: 'parado',
  failed: 'com falha',
};

export function estadoServico(estado: string): string {
  return ESTADOS[estado] ?? 'desconhecido';
}

/** Faixa em texto: "144,0000 a 148,0000 MHz". */
export function intervalo(inicio: number, fim: number): string {
  return `${mhz(inicio)} a ${mhz(fim)} MHz`;
}

export type Modo = CanalHotspot['modo'];

export const NOME_MODO: Record<Modo, string> = {
  simplex: 'Simplex (IVG)',
  duplex: 'Duplex (repetidora)',
};

/** Faixas que têm canais no modo, na ordem da tabela ("2 m", "1,3 m", "70 cm"). */
export function faixasDoModo(canais: CanalHotspot[], modo: Modo): string[] {
  return [...new Set(canais.filter((c) => c.modo === modo).map((c) => c.faixa))];
}

/** Canais de uma faixa num modo, agrupados por plano (2 m tem três planos de repetidora). */
export function planosDe(
  canais: CanalHotspot[],
  modo: Modo,
  faixa: string,
): { plano: string; canais: CanalHotspot[] }[] {
  const grupos = new Map<string, CanalHotspot[]>();
  for (const c of canais) {
    if (c.modo !== modo || c.faixa !== faixa) continue;
    grupos.set(c.plano, [...(grupos.get(c.plano) ?? []), c]);
  }
  return [...grupos].map(([plano, lista]) => ({ plano, canais: lista }));
}

/** Chave única de um canal (o mesmo par RX/TX não se repete na tabela). */
export function chaveCanal(c: Pick<CanalHotspot, 'rx_hz' | 'tx_hz'>): string {
  return `${c.rx_hz}-${c.tx_hz}`;
}

/** O canal do plano com esse RX e TX, se houver. */
export function acharCanal(
  canais: CanalHotspot[],
  rx: number | null | undefined,
  tx: number | null | undefined,
): CanalHotspot | undefined {
  return canais.find((c) => c.rx_hz === rx && c.tx_hz === tx);
}

/** Texto da opção: "Canal 8 · 434,2000 / 439,2000" ou, no simplex, "Canal 1 · 433,0650". */
export function rotuloCanal(c: CanalHotspot): string {
  const freq = c.modo === 'simplex' ? mhz(c.rx_hz) : `${mhz(c.rx_hz)} / ${mhz(c.tx_hz)}`;
  return `Canal ${c.n} · ${freq}`;
}

export interface LinhaPlano {
  modo: Modo;
  faixa: string;
  plano: string;
  canais: number;
  rx: string;
  deslocamento: string | null;
  fonte: string;
}

/** Um plano por linha, para o quadro da tabela: RX do primeiro ao último canal e o deslocamento. */
export function linhasDoPlano(canais: CanalHotspot[]): LinhaPlano[] {
  const linhas: LinhaPlano[] = [];
  for (const modo of ['simplex', 'duplex'] as const) {
    for (const faixa of faixasDoModo(canais, modo)) {
      for (const { plano, canais: lista } of planosDe(canais, modo, faixa)) {
        const primeiro = lista[0];
        const ultimo = lista[lista.length - 1];
        const ed = primeiro.tx_hz - primeiro.rx_hz;
        linhas.push({
          modo,
          faixa,
          plano,
          canais: lista.length,
          rx: `${mhz(primeiro.rx_hz)} a ${mhz(ultimo.rx_hz)}`,
          deslocamento: ed === 0 ? null : `${ed > 0 ? '+' : '−'}${mhz(Math.abs(ed))}`,
          fonte: primeiro.fonte,
        });
      }
    }
  }
  return linhas;
}
