// SPDX-License-Identifier: GPL-3.0-or-later
import { describe, expect, it } from 'vitest';

import { apagar, inserir } from './teclado';

describe('teclado na tela', () => {
  it('insere no cursor e substitui a seleção', () => {
    expect(inserir('PY2', 3, 3, 'XYZ')).toEqual({ valor: 'PY2XYZ', cursor: 6 });
    expect(inserir('PYxYZ', 2, 3, '2X')).toEqual({ valor: 'PY2XYZ', cursor: 4 });
    expect(inserir('', 5, 9, 'a')).toEqual({ valor: 'a', cursor: 1 });
  });
  it('apaga antes do cursor ou a seleção', () => {
    expect(apagar('PY2XYZ', 6, 6)).toEqual({ valor: 'PY2XY', cursor: 5 });
    expect(apagar('PY2XYZ', 2, 4)).toEqual({ valor: 'PYYZ', cursor: 2 });
    expect(apagar('abc', 0, 0)).toEqual({ valor: 'abc', cursor: 0 });
  });
});
