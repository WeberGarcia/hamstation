// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test } from '@playwright/test';

// O backend dos testes lê os arquivos de exemplo em tests/backend/dados/noaa.
const URL = 'http://127.0.0.1:8765/';

test('propagação mostra os índices do NOAA com fonte e horário', async ({ page }) => {
  await page.goto(`${URL}#/propagacao`);
  await expect(page.getByTestId('valor-Fluxo solar (SFI)')).toHaveText('148');
  await expect(page.getByTestId('valor-Índice Kp')).toHaveText('2,67');
  await expect(page.getByTestId('valor-Índice A')).toHaveText('12');
  await expect(page.getByTestId('valor-Manchas solares')).toHaveText('118');
  await expect(page.getByTestId('valor-Raios X')).toHaveText('B3.0');
  await expect(page.getByTestId('valor-Vento solar')).toHaveText('512');
  await expect(page.getByTestId('escala-G')).toHaveText('G0');

  const sfi = page.getByRole('region', { name: 'Fluxo solar (SFI)' });
  await expect(sfi).toContainText('NOAA SWPC · medido');
  await expect(sfi).toContainText('UTC');
  // Previsão sempre identificada como tal.
  await expect(page.getByRole('region', { name: 'Escalas NOAA' })).toContainText('PREVISÃO');
});

test('propagação cabe na tela de 7"', async ({ page }) => {
  await page.goto(`${URL}#/propagacao`);
  await expect(page.getByTestId('valor-Raios X')).toBeVisible();
  const largura = await page.evaluate(() => document.documentElement.scrollWidth);
  const altura = await page.evaluate(() => document.documentElement.scrollHeight);
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});

test('fontes do NOAA aparecem na página de fontes', async ({ page }) => {
  await page.goto(`${URL}#/fontes`);
  await expect(
    page.getByRole('row').filter({ hasText: 'Índice Kp · NOAA SWPC' }),
  ).toContainText('Funcionando');
});

test('em demonstração os dados solares aparecem como simulados', async ({ page }) => {
  await page.goto('http://127.0.0.1:8766/#/propagacao');
  await expect(page.getByTestId('valor-Raios X')).toHaveText('B3.0');
  await expect(page.getByRole('region', { name: 'Escalas NOAA' })).toContainText('SIMULADO');
});
