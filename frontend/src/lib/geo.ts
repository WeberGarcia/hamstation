// SPDX-License-Identifier: GPL-3.0-or-later
// Grid locator (Maidenhead) e cálculos de círculo máximo: distância e rumo.

const RAD = Math.PI / 180;
const RAIO_TERRA_KM = 6371;
const LOCATOR = /^[A-R]{2}[0-9]{2}([A-X]{2})?$/i;

export interface Coordenadas {
  lat: number;
  lon: number;
}

/** Centro do quadrado (4 caracteres) ou subquadrado (6) do grid locator. */
export function locatorParaCoordenadas(locator: string | null | undefined): Coordenadas | null {
  const l = locator?.trim().toUpperCase() ?? '';
  if (!LOCATOR.test(l)) return null;
  let lon = (l.charCodeAt(0) - 65) * 20 - 180 + Number(l[2]) * 2;
  let lat = (l.charCodeAt(1) - 65) * 10 - 90 + Number(l[3]);
  if (l.length === 6) {
    lon += ((l.charCodeAt(4) - 65) * 5) / 60 + 2.5 / 60;
    lat += ((l.charCodeAt(5) - 65) * 2.5) / 60 + 1.25 / 60;
  } else {
    lon += 1;
    lat += 0.5;
  }
  return { lat, lon };
}

/** Distância pelo caminho curto (km). */
export function distanciaKm(a: Coordenadas, b: Coordenadas): number {
  const dLat = (b.lat - a.lat) * RAD;
  const dLon = (b.lon - a.lon) * RAD;
  const h =
    Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * RAD) * Math.cos(b.lat * RAD) * Math.sin(dLon / 2) ** 2;
  return 2 * RAIO_TERRA_KM * Math.asin(Math.min(1, Math.sqrt(h)));
}

/** Rumo inicial pelo caminho curto (graus a partir do norte verdadeiro). */
export function rumo(a: Coordenadas, b: Coordenadas): number {
  const dLon = (b.lon - a.lon) * RAD;
  const y = Math.sin(dLon) * Math.cos(b.lat * RAD);
  const x =
    Math.cos(a.lat * RAD) * Math.sin(b.lat * RAD) -
    Math.sin(a.lat * RAD) * Math.cos(b.lat * RAD) * Math.cos(dLon);
  return ((Math.atan2(y, x) / RAD) % 360 + 360) % 360;
}

/** Caminho longo: a volta pelo outro lado da Terra. */
export function caminhoLongo(a: Coordenadas, b: Coordenadas): { km: number; rumo: number } {
  return { km: 2 * Math.PI * RAIO_TERRA_KM - distanciaKm(a, b), rumo: (rumo(a, b) + 180) % 360 };
}

const PONTOS = ['N', 'NE', 'L', 'SE', 'S', 'SO', 'O', 'NO'];

/** Ponto cardeal em português (L = leste, O = oeste). */
export function pontoCardeal(graus: number): string {
  return PONTOS[Math.round(graus / 45) % 8];
}
