// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test } from '@playwright/test';

// A estação da porta 8771 tem grid (GG87jc); o CelesTrak falso devolve 5
// satélites reais (ISS, SO-50, AO-7, AO-10 e um de 6 dígitos).
const COM_GRID = 'http://127.0.0.1:8771/';
const SEM_GRID = 'http://127.0.0.1:8765/';

test('satélites mostram as próximas passagens e o gráfico polar', async ({ page }) => {
  await page.goto(`${COM_GRID}#/satelites`);
  await page.getByRole('button', { name: 'Todos', exact: true }).click();
  const linhas = page.getByTestId('satelite-passagem');
  await expect(linhas.first()).toBeVisible();
  expect(await linhas.count()).toBeGreaterThan(3);
  await expect(page.getByTestId('satelites-trajeto')).toBeVisible();
  await expect(page.getByTestId('satelites-credito')).toContainText('CelesTrak');
  await expect(page.getByTestId('satelites-visiveis')).toContainText('no céu agora');

  // Escolher outra passagem troca o gráfico e o resumo.
  await linhas.nth(1).click();
  await expect(linhas.nth(1)).toHaveClass(/selecionada/);

  // Frequências do SO-50 (repetidora FM) vindas do SatNOGS.
  await page.getByTestId('satelite-passagem').filter({ hasText: 'SO-50' }).first().click();
  const freqs = page.getByTestId('satelites-frequencias');
  await expect(freqs).toContainText('Repetidora FM');
  // Com o SO-50 no céu, a tela mostra a subida já corrigida pelo Doppler
  // (até ±3,5 kHz em 145,85 MHz): 145,8465 a 145,8535.
  await expect(freqs).toContainText(/145,8(4[6-9]|5[0-3])/);
  await expect(page.getByTestId('satelites-credito')).toContainText('SatNOGS');

  // Favoritos: a ISS é favorita por padrão; o AO-10 não.
  await page.getByRole('button', { name: 'Favoritos', exact: true }).click();
  await expect(page.getByText('PHASE 3B (AO-10)')).toHaveCount(0);

  const { largura, altura } = await page.evaluate(() => ({
    largura: document.documentElement.scrollWidth,
    altura: document.documentElement.scrollHeight,
  }));
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});

test('estrela põe e tira o satélite dos favoritos', async ({ page }) => {
  await page.goto(`${COM_GRID}#/satelites`);
  await page.getByRole('button', { name: 'Todos', exact: true }).click();
  const estrela = page.getByRole('button', { name: 'Pôr PHASE 3B (AO-10) nos favoritos' }).first();
  // A estrela muda na hora; o servidor grava em seguida.
  const gravou = page.waitForResponse(
    (r) => r.url().endsWith('/api/v1/satelites/preferencias') && r.request().method() === 'PUT',
  );
  await estrela.click();
  await gravou;
  await expect(
    page.getByRole('button', { name: 'Tirar PHASE 3B (AO-10) dos favoritos' }).first(),
  ).toBeVisible();
  const prefs = await (await page.request.get(`${COM_GRID}api/v1/satelites/preferencias`)).json();
  expect(prefs.favoritos).toContain(14129);
  await page.getByRole('button', { name: 'Tirar PHASE 3B (AO-10) dos favoritos' }).first().click();
  await expect(estrela).toBeVisible();
});

test('sem grid locator os satélites pedem o grid', async ({ page }) => {
  await page.goto(`${SEM_GRID}#/satelites`);
  await expect(page.getByTestId('satelites-sem-grid')).toContainText('grid locator');
});

test('aba Mapa mostra os satélites, o alcance e o rastro', async ({ page }) => {
  await page.goto(`${COM_GRID}#/satelites`);
  await page.getByRole('tab', { name: 'Mapa' }).click();
  await page.getByRole('button', { name: 'Todos', exact: true }).click();
  await expect(page.getByTestId('satelites-mapa')).toBeVisible();
  await expect(page.getByTestId('satelite-mapa')).toHaveCount(5);
  await page.getByTestId('satelite-mapa').filter({ hasText: 'ISS' }).click();
  await expect(page.getByTestId('satelites-alcance')).toBeVisible();
  await expect(page.getByTestId('satelites-rastro')).toBeVisible();
  await expect(page.getByText('km de altitude')).toBeVisible();
  // A aba volta para Passagens para não afetar os outros testes.
  await page.getByRole('tab', { name: 'Passagens' }).click();
});
