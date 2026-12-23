// SPDX-License-Identifier: GPL-3.0-or-later
/**
 * APRS na interface: o nome de cada símbolo (tabela + código), agrupado em
 * categorias para a cor no mapa, e a formatação de distância e rumo.
 * Nomes próprios em português, seguindo a lista de símbolos do APRS 1.0.1.
 */
import { pontoCardeal } from './geo';

export type CategoriaAprs =
  | 'veiculo'
  | 'fixa'
  | 'digi'
  | 'clima'
  | 'repetidora'
  | 'pessoa'
  | 'aereo'
  | 'nautico'
  | 'servico'
  | 'outro';

type Simbolo = [nome: string, categoria: CategoriaAprs];

const PRIMARIA: Record<string, Simbolo> = {
  '!': ['Polícia', 'servico'],
  '#': ['Digipeater', 'digi'],
  $: ['Telefone', 'fixa'],
  '%': ['DX Cluster', 'fixa'],
  '&': ['Gateway HF', 'digi'],
  "'": ['Avião pequeno', 'aereo'],
  '-': ['Casa', 'fixa'],
  ';': ['Acampamento', 'pessoa'],
  '<': ['Moto', 'veiculo'],
  '=': ['Trem', 'veiculo'],
  '>': ['Carro', 'veiculo'],
  '?': ['Servidor', 'fixa'],
  A: ['Posto de socorro', 'servico'],
  C: ['Canoa', 'nautico'],
  E: ['Evento', 'outro'],
  F: ['Trator', 'veiculo'],
  H: ['Hotel', 'fixa'],
  I: ['Estação TCP/IP', 'fixa'],
  K: ['Escola', 'fixa'],
  O: ['Balão', 'aereo'],
  P: ['Polícia', 'servico'],
  R: ['Motorhome', 'veiculo'],
  U: ['Ônibus', 'veiculo'],
  X: ['Helicóptero', 'aereo'],
  Y: ['Veleiro', 'nautico'],
  '[': ['Pessoa', 'pessoa'],
  '^': ['Avião', 'aereo'],
  _: ['Estação meteorológica', 'clima'],
  '`': ['Antena parabólica', 'fixa'],
  a: ['Ambulância', 'servico'],
  b: ['Bicicleta', 'veiculo'],
  f: ['Bombeiros', 'servico'],
  g: ['Planador', 'aereo'],
  h: ['Hospital', 'servico'],
  j: ['Jipe', 'veiculo'],
  k: ['Caminhonete', 'veiculo'],
  l: ['Notebook', 'pessoa'],
  n: ['Nó', 'digi'],
  o: ['Defesa Civil', 'servico'],
  r: ['Repetidora', 'repetidora'],
  s: ['Barco', 'nautico'],
  u: ['Caminhão', 'veiculo'],
  v: ['Van', 'veiculo'],
  y: ['Casa com yagi', 'fixa'],
};

const ALTERNATIVA: Record<string, Simbolo> = {
  '#': ['Digipeater', 'digi'],
  '&': ['Gateway', 'digi'],
  '-': ['Casa (HF)', 'fixa'],
  '>': ['Carro', 'veiculo'],
  '^': ['Avião', 'aereo'],
  _: ['Estação meteorológica', 'clima'],
  a: ['ARES/RACES', 'servico'],
  k: ['Utilitário', 'veiculo'],
  m: ['Marco de rodovia', 'outro'],
  n: ['Triângulo (alerta)', 'outro'],
  r: ['Banheiros', 'outro'],
  s: ['Navio', 'nautico'],
  u: ['Caminhão', 'veiculo'],
  v: ['Van', 'veiculo'],
};

/**
 * Nome e categoria do símbolo; tabelas de sobreposição usam a alternativa.
 * Pelo comentário, hotspots e repetidoras MMDVM (Pi-Star, WPSD, DMRGateway)
 * são reconhecidos mesmo com símbolos pouco comuns.
 */
export function simbolo(
  tabela: string,
  codigo: string,
  comentario = '',
): { nome: string; categoria: CategoriaAprs } {
  if (/\bMMDVM\b/i.test(comentario)) {
    return { nome: 'Hotspot/repetidora MMDVM', categoria: 'repetidora' };
  }
  const s = (tabela === '/' ? PRIMARIA : ALTERNATIVA)[codigo] ?? PRIMARIA[codigo];
  return s ? { nome: s[0], categoria: s[1] } : { nome: 'Estação', categoria: 'outro' };
}

const km = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });

export function distancia(d: number | null | undefined, rumo: number | null | undefined): string {
  if (d == null) return '—';
  const texto = d < 10 ? `${km.format(d)} km` : `${Math.round(d)} km`;
  return rumo == null ? texto : `${texto} ${pontoCardeal(rumo)}`;
}

const PASSO_ANEIS: Record<number, number> = { 5: 1, 10: 2.5, 25: 5, 50: 10, 300: 100, 500: 100 };

/** Os anéis do mapa, em distâncias redondas até o raio. */
export function aneis(raioKm: number): number[] {
  const passo = PASSO_ANEIS[raioKm] ?? raioKm / 4;
  const lista: number[] = [];
  for (let r = passo; r <= raioKm + 1e-9; r += passo) lista.push(Math.round(r * 10) / 10);
  return lista;
}

const ESCALAS = [5, 10, 25, 50, 100, 200, 300, 500];

/** Raio do mapa: o menor valor redondo que mostra a estação mais distante. */
export function raioMapa(raioFiltroKm: number, distancias: (number | null)[]): number {
  const maior = Math.max(0, ...distancias.filter((d): d is number => d != null));
  const escala = ESCALAS.find((e) => e >= maior * 1.1) ?? raioFiltroKm;
  return Math.min(raioFiltroKm, escala);
}

/** Quais rótulos cabem sem encostar em outro (os primeiros da lista têm prioridade). */
export function rotulosLivres(
  pontos: { x: number; y: number }[],
  largura = 54,
  altura = 11,
): boolean[] {
  const ocupados: { x: number; y: number }[] = [];
  return pontos.map((p) => {
    const livre = ocupados.every(
      (o) => Math.abs(o.x - p.x) >= largura || Math.abs(o.y - p.y) >= altura,
    );
    if (livre) ocupados.push(p);
    return livre;
  });
}
