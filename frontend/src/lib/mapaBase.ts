// SPDX-License-Identifier: GPL-3.0-or-later
/**
 * Base dos mapas-múndi (Propagação e Satélites): projeção equiretangular com
 * 1 grau = 1 unidade (x = lon + 180, y = 90 - lat), continentes, grade e a
 * sombra da noite com a linha cinza.
 */
import { geoEquirectangular, geoGraticule10, geoPath } from 'd3-geo';
import type { FeatureCollection, MultiPolygon, Polygon } from 'geojson';
import { feature } from 'topojson-client';
import type { GeometryCollection, Topology } from 'topojson-specification';
import terra from 'world-atlas/land-110m.json';

import { alturaSol, ALTURA_CREPUSCULO } from './sol';

export const projecao = geoEquirectangular()
  .scale(180 / Math.PI)
  .translate([180, 90]);
export const caminho = geoPath(projecao);
const topo = terra as unknown as Topology<{ land: GeometryCollection }>;
export const continentes = caminho(
  feature(topo, topo.objects.land) as FeatureCollection<Polygon | MultiPolygon>,
);
export const grade = caminho(geoGraticule10());

export function ponto(c: { lat: number; lon: number }): { x: number; y: number } {
  return { x: c.lon + 180, y: 90 - c.lat };
}

/** Imagem de 360×180 com a noite escura e a linha cinza em âmbar. */
export function sombra(s: { lat: number; lon: number }): string {
  if (typeof document === 'undefined') return '';
  const tela = document.createElement('canvas');
  tela.width = 360;
  tela.height = 180;
  const ctx = tela.getContext('2d');
  if (!ctx) return '';
  const img = ctx.createImageData(360, 180);
  for (let y = 0; y < 180; y++) {
    const lat = 89.5 - y;
    for (let x = 0; x < 360; x++) {
      const el = alturaSol(lat, x - 179.5, s);
      const escuro = Math.min(1, Math.max(0, -el / 12)) * 0.72;
      const faixa = Math.max(0, 1 - Math.abs(el - ALTURA_CREPUSCULO / 2) / 4) * 0.34;
      const total = escuro + faixa * (1 - escuro);
      const i = (y * 360 + x) * 4;
      if (total > 0) {
        const p = faixa / (escuro + faixa);
        img.data[i] = 3 + p * 252;
        img.data[i + 1] = 8 + p * 171;
        img.data[i + 2] = 20 + p * 51;
        img.data[i + 3] = total * 255;
      }
    }
  }
  ctx.putImageData(img, 0, 0);
  return tela.toDataURL();
}
