// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test } from '@playwright/test';

const NORMAL = 'http://127.0.0.1:8765/';
const DEMO = 'http://127.0.0.1:8766/';

test('cabe em 1024×600 sem rolagem horizontal', async ({ page }) => {
  await page.goto(NORMAL);
  await expect(page.getByText('Ao vivo')).toBeVisible();
  const { largura, altura } = await page.evaluate(() => ({
    largura: document.documentElement.scrollWidth,
    altura: document.documentElement.scrollHeight,
  }));
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});

test('barra superior mostra estação, relógios e estados sem CAT', async ({ page }) => {
  await page.goto(NORMAL);
  await expect(page.getByRole('banner').getByText('PY2TESTE', { exact: true })).toBeVisible();
  await expect(page.getByRole('banner').getByText('HamStation')).toBeVisible();
  await expect(page.getByTestId('hora-utc')).toHaveText(/^\d{2}:\d{2}:\d{2}$/);
  await expect(page.getByTestId('hora-local')).toHaveText(/^\d{2}:\d{2}:\d{2}$/);
  // O CAT saiu do escopo (ADR 0002): a barra não mostra mais esse indicador.
  await expect(page.getByRole('banner').getByText('CAT', { exact: true })).toHaveCount(0);
  const sistema = page.getByRole('banner').getByRole('status').last();
  await expect(sistema).toBeVisible();
  // Nada da barra pode ficar cortado na borda da tela de 7".
  const caixa = await sistema.boundingBox();
  expect(caixa!.x + caixa!.width).toBeLessThanOrEqual(1024 - 4);
  const barra = page.getByRole('banner');
  const transborda = await barra.evaluate((el) => el.scrollWidth > el.clientWidth);
  expect(transborda).toBe(false);
});

test('dados ao vivo chegam pelo WebSocket com fonte e horário', async ({ page }) => {
  await page.goto(NORMAL);
  const computador = page.getByRole('region', { name: 'Computador' });
  await expect(computador.getByRole('meter', { name: 'CPU' })).toBeVisible();
  await expect(computador.getByText(/Fonte: computador local · atualizado há \d+ s/)).toBeVisible();
  const modulos = page.getByRole('region', { name: 'Módulos' });
  await expect(modulos.getByRole('listitem').filter({ hasText: 'Sistema' })).toContainText(
    'Funcionando',
  );
  await expect(modulos.getByRole('listitem').filter({ hasText: 'Propagação' })).toContainText(
    'Funcionando',
  );
});

test('campos não informados aparecem vazios, sem inventar dados', async ({ page }) => {
  await page.goto(NORMAL);
  await expect(page.getByRole('region', { name: 'Estação' }).getByText('não informado')).toHaveCount(3);
});

test('sem modo demonstração não há faixa', async ({ page }) => {
  await page.goto(NORMAL);
  await expect(page.getByText('Ao vivo')).toBeVisible();
  await expect(page.getByText(/^DEMONSTRAÇÃO/)).toHaveCount(0);
});

test('modo demonstração mostra a faixa e marca os dados como simulados', async ({ page }) => {
  await page.goto(DEMO);
  await expect(page.getByRole('alert')).toContainText('DEMONSTRAÇÃO');
  await expect(page.getByRole('region', { name: 'Computador' }).getByText('SIMULADO')).toBeVisible();
});

test('alvos de toque dos módulos têm pelo menos 48 px', async ({ page }) => {
  await page.goto(NORMAL);
  const item = page.getByRole('region', { name: 'Módulos' }).getByRole('listitem').first();
  const caixa = await item.boundingBox();
  expect(caixa?.height).toBeGreaterThanOrEqual(48);
});
