// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from "vitest";

import {
  decorrido,
  deslocamento,
  destino,
  duracao,
  medidas,
  mhz,
  plural,
  origem,
  ultimaDoCanal,
} from "./mmdvm";
import type { TransmissaoMmdvm } from "./tipos";

const base: TransmissaoMmdvm = {
  id: 1,
  canal: "DMR2",
  modo: "DMR",
  slot: 2,
  origem: "rede",
  de: "Q1ABC",
  para: "724",
  grupo: true,
  via: null,
  inicio: "2026-12-21T15:00:01+00:00",
  fim: "2026-12-21T15:00:09+00:00",
  duracao_s: 8.3,
  ber_pct: 0,
  perda_pct: 2,
  rssi_dbm: null,
  resultado: "ok",
  qualidade: "regular",
};

describe("painel MMDVM", () => {
  it("formata frequências em MHz e o deslocamento do duplex", () => {
    expect(mhz(438_800_000)).toBe("438,8000");
    expect(mhz(null)).toBe("—");
    expect(deslocamento(433_800_000, 438_800_000)).toBe("+5,0000 MHz");
    expect(deslocamento(438_800_000, 433_800_000)).toBe("−5,0000 MHz");
    expect(deslocamento(435_000_000, 435_000_000)).toBeNull();
  });

  it("mostra o destino conforme o modo", () => {
    expect(destino(base)).toBe("TG 724");
    expect(destino({ ...base, grupo: false, para: "7240002" })).toBe("7240002");
    expect(
      destino({ ...base, modo: "YSF", canal: "YSF", para: "DG-ID 0" }),
    ).toBe("DG-ID 0");
  });

  it("não afirma transmissão de RF pelo hotspot", () => {
    expect(origem(base)).toBe("da rede");
    expect(origem(base, true)).toBe("recebendo da rede");
    expect(origem({ ...base, origem: "rf" }, true)).toBe("recebendo por RF");
    for (const texto of [origem(base), origem(base, true)])
      expect(texto).not.toMatch(/transmit/i);
  });

  it("junta as medidas de qualidade", () => {
    expect(medidas(base)).toBe("BER 0 % · perda 2 %");
    expect(
      medidas({ ...base, perda_pct: null, ber_pct: 0.4, rssi_dbm: -74 }),
    ).toBe("BER 0,4 % · −74 dBm");
  });

  it("formata tempos", () => {
    const agora = new Date("2026-12-21T15:01:16Z");
    expect(decorrido("2026-12-21T15:01:04Z", agora)).toBe("12 s");
    expect(decorrido("2026-12-21T15:00:01Z", agora)).toBe("1:15");
    expect(duracao(8.3)).toBe("8,3 s");
    expect(duracao(180)).toBe("3 min 00 s");
    expect(duracao(null)).toBe("—");
  });

  it("acha a última transmissão de cada canal, sem as recusadas", () => {
    const lista = [
      {
        ...base,
        id: 3,
        canal: "DMR1" as const,
        resultado: "rejeitado" as const,
      },
      { ...base, id: 2, canal: "DMR1" as const },
      base,
    ];
    expect(ultimaDoCanal(lista, ["DMR1"])?.id).toBe(2);
    expect(ultimaDoCanal(lista, ["YSF"])).toBeUndefined();
  });
});
