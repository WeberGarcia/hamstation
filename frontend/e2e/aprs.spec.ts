// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test } from '@playwright/test';

// A estação da porta 8771 tem grid (GG87jc); o APRS-IS falso (porta 8774)
// envia estações, um objeto e um item com indicativos fictícios.
const COM_GRID = 'http://127.0.0.1:8771/';
const SEM_GRID = 'http://127.0.0.1:8765/';

test('APRS lista as estações em volta com tipo, distância e detalhes', async ({ page }) => {
  await page.goto(`${COM_GRID}#/aprs`);
  await page.getByRole('tab', { name: 'Lista' }).click();
  await expect(page.getByTestId('aprs-estado')).toContainText('ao vivo');
  const linhas = page.getByTestId('aprs-estacao');
  await expect(linhas).toHaveCount(6);
  await expect(linhas.filter({ hasText: 'Q2BBB-9' })).toContainText('Carro');
  await expect(linhas.filter({ hasText: 'REP145.21' })).toContainText('Objeto · Repetidora');
  await expect(linhas.filter({ hasText: 'EVENTO' })).toContainText('Item');
  await expect(linhas.filter({ hasText: 'Q3CCC-7' })).toContainText('km/h');
  // Mensagens, status e pacotes inválidos não entram.
  await expect(linhas.filter({ hasText: 'Q5EEE' })).toHaveCount(0);
  await expect(page.getByTestId('aprs-resumo')).toContainText('raio de 100 km');

  // Estação meteorológica: o detalhe mostra o tempo.
  await linhas.filter({ hasText: 'Q4DDD-13' }).click();
  const detalhe = page.getByTestId('aprs-detalhe');
  await expect(detalhe).toContainText('Estação meteorológica');
  await expect(page.getByTestId('aprs-clima')).toContainText('27,8 °C');
  await expect(page.getByTestId('aprs-credito')).toContainText('APRS-IS');
  await expect(page.getByTestId('aprs-credito')).toContainText('nada é transmitido');

  const { largura, altura } = await page.evaluate(() => ({
    largura: document.documentElement.scrollWidth,
    altura: document.documentElement.scrollHeight,
  }));
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});

test('mapa do APRS mostra as estações e escolhe pelo toque', async ({ page }) => {
  await page.goto(`${COM_GRID}#/aprs`);
  await page.getByRole('tab', { name: 'Mapa' }).click();
  await expect(page.getByTestId('aprs-mapa')).toBeVisible();
  await expect(page.getByTestId('aprs-ponto')).toHaveCount(6);
  // Estações a poucos km ficam sobrepostas neste raio; o teclado escolhe sem ambiguidade.
  await page.getByRole('button', { name: /^EVENTO,/ }).press('Enter');
  await expect(page.getByTestId('aprs-detalhe')).toContainText('EVENTO');
  await expect(page.getByTestId('aprs-detalhe')).toContainText('Q1AAA-10');
  await page.getByRole('tab', { name: 'Lista' }).click();
});

test('ajustes do APRS mudam o raio e são salvos', async ({ page, request }) => {
  await page.goto(`${COM_GRID}#/aprs`);
  await page.getByRole('button', { name: 'Ajustes' }).click();
  const ajustes = page.getByRole('region', { name: 'Ajustes do APRS' });
  await ajustes.getByRole('button', { name: '50 km' }).click();
  await expect(ajustes.getByRole('button', { name: '50 km' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  // A estação reconecta com o filtro novo.
  await expect(page.getByTestId('aprs-resumo')).toContainText('raio de 50 km');
  const prefs = await (await request.get(`${COM_GRID}api/v1/aprs/preferencias`)).json();
  expect(prefs.raio_km).toBe(50);
  await ajustes.getByRole('button', { name: '100 km' }).click();
  await expect(page.getByTestId('aprs-resumo')).toContainText('raio de 100 km');
});

test('sem grid locator o APRS pede o grid', async ({ page }) => {
  await page.goto(`${SEM_GRID}#/aprs`);
  await expect(page.getByTestId('aprs-sem-grid')).toBeVisible();
});
