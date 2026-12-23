// SPDX-License-Identifier: GPL-3.0-or-later
// Textos e formatos do painel do hotspot MMDVM (Fase 6, entrega 6a).

import type { CanalMmdvm, TransmissaoMmdvm } from "./tipos";

export const CANAIS_DMR: CanalMmdvm[] = ["DMR1", "DMR2"];
export const OUTROS_MODOS: CanalMmdvm[] = ["YSF", "P25", "NXDN", "D-Star"];

/** 438800000 → "438,8000" (MHz, quatro casas, como no rádio). */
export function mhz(hz: number | null | undefined): string {
  if (!hz) return "—";
  return (hz / 1e6).toLocaleString("pt-BR", {
    minimumFractionDigits: 4,
    maximumFractionDigits: 4,
  });
}

/** Deslocamento entre TX e RX, com sinal: "+5,0000 MHz". */
export function deslocamento(
  rx: number | null,
  tx: number | null,
): string | null {
  if (!rx || !tx || rx === tx) return null;
  const d = (tx - rx) / 1e6;
  const texto = Math.abs(d).toLocaleString("pt-BR", {
    minimumFractionDigits: 4,
    maximumFractionDigits: 4,
  });
  return `${d > 0 ? "+" : "−"}${texto} MHz`;
}

export function nomeCanal(canal: CanalMmdvm): string {
  if (canal === "DMR1") return "DMR · Slot 1";
  if (canal === "DMR2") return "DMR · Slot 2";
  if (canal === "YSF") return "C4FM (YSF)";
  return canal;
}

/** "TG 724", "DG-ID 0", um indicativo ou o ID de uma chamada privada. */
export function destino(t: TransmissaoMmdvm): string {
  if (!t.para) return "—";
  if (t.grupo && t.modo !== "YSF" && !t.para.startsWith("DG-ID"))
    return `TG ${t.para}`;
  return t.para;
}

const RESULTADOS: Record<TransmissaoMmdvm["resultado"], string> = {
  no_ar: "no ar",
  ok: "encerrada",
  perdida: "sinal perdido",
  esgotado: "tempo esgotado",
  sem_fim: "sem registro de fim",
  rejeitado: "recusada pelo hotspot",
};

export function resultado(t: TransmissaoMmdvm): string {
  return RESULTADOS[t.resultado];
}

/**
 * De onde veio a transmissão. Só diz o que o log do MMDVMHost registrou: não
 * afirma que houve transmissão de RF pelo hotspot (seção 8).
 */
export function origem(t: TransmissaoMmdvm, noAr = false): string {
  if (t.origem === "rf") return noAr ? "recebendo por RF" : "recebida por RF";
  if (t.origem === "rede") return noAr ? "recebendo da rede" : "da rede";
  return "";
}

/** "BER 0,4 % · perda 2 % · −74 dBm" com o que houver. */
export function medidas(t: TransmissaoMmdvm, comRssi = true): string {
  const partes: string[] = [];
  const n = (v: number) =>
    v.toLocaleString("pt-BR", { maximumFractionDigits: 1 });
  if (t.ber_pct !== null) partes.push(`BER ${n(t.ber_pct)} %`);
  if (t.perda_pct !== null) partes.push(`perda ${n(t.perda_pct)} %`);
  if (t.rssi_dbm !== null)
    partes.push(`${t.rssi_dbm < 0 ? "−" : ""}${Math.abs(t.rssi_dbm)} dBm`);
  return partes.join(" · ");
}

/** Segundos desde o início, para o cronômetro de quem está no ar. */
export function decorrido(inicio: string, agora: Date): string {
  const s = Math.max(
    0,
    Math.round((agora.getTime() - Date.parse(inicio)) / 1000),
  );
  return s < 60
    ? `${s} s`
    : `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export function duracao(s: number | null): string {
  if (s === null) return "—";
  if (s < 60)
    return `${s.toLocaleString("pt-BR", { maximumFractionDigits: 1 })} s`;
  return `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, "0")} s`;
}

/** A última transmissão encerrada de um canal. */
export function ultimaDoCanal(
  ultimas: TransmissaoMmdvm[],
  canais: CanalMmdvm[],
): TransmissaoMmdvm | undefined {
  return ultimas.find(
    (t) => canais.includes(t.canal) && t.resultado !== "rejeitado",
  );
}

/** "1 chamada", "9 chamadas". */
export function plural(n: number, singular: string, pluralTexto = `${singular}s`): string {
  return `${n.toLocaleString('pt-BR')} ${n === 1 ? singular : pluralTexto}`;
}
