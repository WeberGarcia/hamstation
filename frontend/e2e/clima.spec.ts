// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test } from '@playwright/test';

// A estação da porta 8771 tem grid locator (GG87jc); o Open-Meteo falso
// (e2e/openmeteo_falso.py) devolve uma resposta real guardada, adiantada até hoje.
const COM_GRID = 'http://127.0.0.1:8771/';
const SEM_GRID = 'http://127.0.0.1:8765/';

test('meteorologia mostra o tempo agora, as próximas horas e 7 dias', async ({ page }) => {
  await page.goto(`${COM_GRID}#/clima`);
  await expect(page.getByTestId('clima-temperatura')).toHaveText('23°');
  await expect(page.getByTestId('clima-descricao')).toHaveText('Nublado');
  await expect(page.getByTestId('clima-vento')).toContainText('4,7 km/h');
  await expect(page.getByTestId('clima-vento')).toContainText('L · fraco');
  await expect(page.getByTestId('clima-hora')).toHaveCount(12);
  await expect(page.getByTestId('clima-dia')).toHaveCount(7);
  await expect(page.getByTestId('clima-credito')).toContainText('Open-Meteo.com (CC BY 4.0)');
  await expect(page.getByTestId('clima-desatualizado')).toHaveCount(0);

  // Risco de raios e vento (calculado da previsão) e avisos oficiais do INMET.
  await expect(page.getByTestId('clima-protecao')).toBeVisible();
  await expect(page.getByTestId('inmet-aviso').first()).toBeVisible();
  await expect(page.getByTestId('inmet-credito')).toContainText('INMET');

  const { largura, altura } = await page.evaluate(() => ({
    largura: document.documentElement.scrollWidth,
    altura: document.documentElement.scrollHeight,
  }));
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});

test('sem grid locator a meteorologia pede o grid', async ({ page }) => {
  await page.goto(`${SEM_GRID}#/clima`);
  await expect(page.getByTestId('clima-sem-grid')).toContainText('grid locator');
});
