// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test } from '@playwright/test';

// Tudo na aba Mapa é calculado no navegador a partir do relógio; a estação
// dos testes não tem grid locator.
const URL = 'http://127.0.0.1:8765/';

test('aba Mapa mostra o mapa, as cinco balizas no ar e pede o grid', async ({ page }) => {
  await page.goto(`${URL}#/propagacao`);
  await page.getByRole('tab', { name: 'Mapa' }).click();

  const mapa = page.getByTestId('mapa-mundi');
  await expect(mapa).toBeVisible();
  // Sombra da noite desenhada como imagem sobre os continentes.
  await expect(mapa.locator('image')).toHaveAttribute('href', /^data:image\/png/);

  for (const khz of [14100, 18110, 21150, 24930, 28200]) {
    await expect(page.getByTestId(`baliza-${khz}`)).toContainText(/[A-Z0-9]{4,6}/);
  }
  await expect(page.getByTestId('dica-grid')).toContainText('grid locator');

  // Tocar numa frequência seleciona a baliza dela.
  await page.getByTestId('baliza-21150').click();
  await expect(page.getByTestId('baliza-21150')).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByTestId('baliza-14100')).toHaveAttribute('aria-pressed', 'false');

  // Alvos de toque e tela de 7".
  const caixa = await page.getByTestId('baliza-14100').boundingBox();
  expect(caixa!.height).toBeGreaterThanOrEqual(48);
  const { largura, altura } = await page.evaluate(() => ({
    largura: document.documentElement.scrollWidth,
    altura: document.documentElement.scrollHeight,
  }));
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});
