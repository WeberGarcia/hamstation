// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import { ehDia, lerDrap, nomeFaixa, nomeVhf, tomCondicao, traduzirMensagem } from './bandas';

describe('bandas e DRAP', () => {
  it('nomeia as faixas e os fenômenos em português', () => {
    expect(nomeFaixa('80m-40m')).toBe('80 e 40 m');
    expect(nomeFaixa('outra')).toBe('outra');
    expect(nomeVhf('E-Skip', 'europe_6m')).toBe('E esporádica 6 m · Europa');
    expect(nomeVhf('novo', 'lugar')).toBe('novo · lugar');
  });

  it('dá o tom de cada condição', () => {
    expect([tomCondicao('boa'), tomCondicao('regular'), tomCondicao('ruim'), tomCondicao(null)]).toEqual([
      'ok',
      'alerta',
      'perigo',
      'neutro',
    ]);
  });

  it('separa dia e noite pelo horário local', () => {
    expect(ehDia(new Date(2026, 11, 17, 12))).toBe(true);
    expect(ehDia(new Date(2026, 11, 17, 5, 59))).toBe(false);
    expect(ehDia(new Date(2026, 11, 17, 18))).toBe(false);
  });

  it('interpreta a absorção do DRAP', () => {
    expect(lerDrap(0).tom).toBe('ok');
    expect(lerDrap(3.2).texto).toContain('160 e 80 m');
    expect(lerDrap(11).tom).toBe('perigo');
    expect(lerDrap(null).texto).toBe('sem dado no seu local');
  });

  it('traduz as mensagens conhecidas do NOAA', () => {
    expect(traduzirMensagem('Normal X-ray Background')).toBe('raios X no nível normal');
    expect(traduzirMensagem('A M1.4 flare is in progress')).toBe('A M1.4 flare is in progress (NOAA)');
    expect(traduzirMensagem(null)).toBeNull();
  });
});
