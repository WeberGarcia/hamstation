// SPDX-License-Identifier: GPL-3.0-or-later
// Balizas do International Beacon Project (NCDXF/IARU): 18 balizas que se
// revezam em 5 frequências num ciclo de 3 minutos, 10 s cada, com 100 W e
// depois 10 W, 1 W e 0,1 W. Basta o relógio da estação (acertado pelo NTP)
// para saber quem está no ar. Lista: ncdxf.org/beacon/beaconlocations.html.

import { locatorParaCoordenadas, type Coordenadas } from './geo';

export interface Baliza {
  indicativo: string;
  local: string;
  locator: string;
  coordenadas: Coordenadas;
}

const LISTA: [string, string, string][] = [
  ['4U1UN', 'Nova York (ONU)', 'FN30as'],
  ['VE8AT', 'Inuvik, Canadá', 'CP38gh'],
  ['W6WX', 'Mt. Umunhum, EUA', 'CM97bd'],
  ['KH6RS', 'Maui, Havaí', 'BL10ts'],
  ['ZL6B', 'Masterton, Nova Zelândia', 'RE78tw'],
  ['VK6RBP', 'Rolystone, Austrália', 'OF87av'],
  ['JA2IGY', 'Mt. Asama, Japão', 'PM84jk'],
  ['RR9O', 'Novosibirsk, Rússia', 'NO14kx'],
  ['VR2B', 'Hong Kong', 'OL72bg'],
  ['4S7B', 'Colombo, Sri Lanka', 'MJ96wv'],
  ['ZS6DN', 'Pretória, África do Sul', 'KG33xi'],
  ['5Z4B', 'Kimathi, Quênia', 'KI88kv'],
  ['4X6TU', 'Tel Aviv, Israel', 'KM72jb'],
  ['OH2B', 'Lohja, Finlândia', 'KP20eh'],
  ['CS3B', 'São Jorge, Madeira', 'IM12jt'],
  ['LU4AA', 'Buenos Aires, Argentina', 'GF05tj'],
  ['OA4B', 'Lima, Peru', 'FH17mw'],
  ['YV5B', 'Caracas, Venezuela', 'FK60nd'],
];

export const BALIZAS: Baliza[] = LISTA.map(([indicativo, local, locator]) => ({
  indicativo,
  local,
  locator,
  coordenadas: locatorParaCoordenadas(locator)!,
}));

/** Frequências em kHz, na ordem em que cada baliza passa por elas. */
export const FREQUENCIAS_KHZ = [14100, 18110, 21150, 24930, 28200];
export const SEGUNDOS_POR_BALIZA = 10;
const CICLO_S = BALIZAS.length * SEGUNDOS_POR_BALIZA;

export interface NoAr {
  khz: number;
  baliza: Baliza;
  /** Segundos que faltam para a próxima baliza nessa frequência. */
  restam: number;
  proxima: Baliza;
}

/** Quem transmite em cada frequência nesse instante (horário UTC). */
export function balizasNoAr(quando: Date): NoAr[] {
  const s = Math.floor(quando.getTime() / 1000) % CICLO_S;
  const vez = Math.floor(s / SEGUNDOS_POR_BALIZA);
  const restam = SEGUNDOS_POR_BALIZA - (s % SEGUNDOS_POR_BALIZA);
  const n = BALIZAS.length;
  return FREQUENCIAS_KHZ.map((khz, faixa) => ({
    khz,
    baliza: BALIZAS[(vez - faixa + n) % n],
    restam,
    proxima: BALIZAS[(vez - faixa + 1 + n) % n],
  }));
}
