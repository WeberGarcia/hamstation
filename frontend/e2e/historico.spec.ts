// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test } from '@playwright/test';

// O NOAA falso (e2e/noaa_falso.py) serve os arquivos de exemplo com os
// horários adiantados para perto de agora.
const URL = 'http://127.0.0.1:8765/';

test('histórico mostra os quatro gráficos com leitura, fonte e UTC', async ({ page }) => {
  await page.goto(`${URL}#/propagacao`);
  await page.getByRole('tab', { name: 'Histórico' }).click();

  for (const nome of ['Índice Kp', 'Raios X (GOES)', 'Vento solar', 'SFI e manchas']) {
    const cartao = page.getByRole('region', { name: `Histórico: ${nome}` });
    await expect(cartao).toContainText('NOAA SWPC · UTC');
    await expect(cartao.locator('canvas')).toBeVisible();
  }
  // Sem cursor, cada gráfico mostra a medição mais recente.
  await expect(page.getByTestId('leitura-kp')).toHaveText('2,67');
  await expect(page.getByTestId('leitura-raiosx')).toHaveText(/^B\d\.\d$/);
  await expect(page.getByTestId('leitura-vento')).toHaveText('512 km/s · Bz -4 nT');
  await expect(page.getByTestId('leitura-sol')).toHaveText('SFI 148 · SSN 118');

  // Tudo cabe na tela de 7".
  const { largura, altura } = await page.evaluate(() => ({
    largura: document.documentElement.scrollWidth,
    altura: document.documentElement.scrollHeight,
  }));
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});

test('tocar no gráfico mostra o valor daquele horário', async ({ page }) => {
  await page.goto(`${URL}#/propagacao`);
  await page.getByRole('tab', { name: 'Histórico' }).click();
  await page.getByRole('radio', { name: '7 dias' }).click();
  await expect(page.getByRole('radio', { name: '7 dias' })).toHaveAttribute('aria-checked', 'true');

  // A tempestade de exemplo (Kp 6,33, G2) fica no começo do período.
  const kp = page.getByRole('img', { name: 'Gráfico do índice Kp' });
  await expect(page.getByTestId('leitura-kp')).toHaveText('2,67');
  const caixa = (await kp.locator('.u-over').boundingBox())!;
  let maior = 0;
  for (let x = caixa.x + 4; x < caixa.x + caixa.width / 2; x += 3) {
    await page.mouse.move(x, caixa.y + caixa.height / 2);
    const texto = (await page.getByTestId('leitura-kp').textContent()) ?? '';
    maior = Math.max(maior, Number(texto.replace(',', '.')) || 0);
  }
  expect(maior).toBe(6.33);
});

test('o período escolhido continua ao voltar para a página', async ({ page }) => {
  await page.goto(`${URL}#/propagacao`);
  await page.getByRole('tab', { name: 'Histórico' }).click();
  await page.getByRole('radio', { name: '30 dias' }).click();
  await page.goto(`${URL}#/alertas`);
  await page.goto(`${URL}#/propagacao`);
  await expect(page.getByRole('radio', { name: '30 dias' })).toHaveAttribute('aria-checked', 'true');
});

test('em demonstração o histórico aparece como simulado', async ({ page }) => {
  await page.goto('http://127.0.0.1:8766/#/propagacao');
  await page.getByRole('tab', { name: 'Histórico' }).click();
  await expect(page.getByRole('region', { name: 'Histórico: Índice Kp' })).toContainText('SIMULADO');
});
