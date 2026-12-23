// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test } from '@playwright/test';

// O hamqsl.com falso serve o XML de exemplo do N0NBH e o NOAA falso o DRAP
// de exemplo (erupção M1.4). A estação dos testes não tem grid locator.
const URL = 'http://127.0.0.1:8765/';

test('aba Bandas mostra a condição de HF, VHF e o DRAP com a fonte', async ({ page }) => {
  await page.goto(`${URL}#/propagacao`);
  await page.getByRole('tab', { name: 'Bandas' }).click();

  const hf = page.getByRole('region', { name: 'Bandas de HF' });
  await expect(page.getByTestId('banda-17m-15m-dia')).toHaveText('boa');
  await expect(page.getByTestId('banda-80m-40m-dia')).toHaveText('regular');
  await expect(page.getByTestId('banda-12m-10m-noite')).toHaveText('ruim');
  await expect(page.getByTestId('banda-80m-40m-noite')).toHaveText('boa');
  await expect(hf).toContainText('VHF');
  await expect(hf).toContainText('Cálculo de N0NBH (hamqsl.com)');

  const drap = page.getByRole('region', { name: 'Absorção em HF' });
  // Sem grid, não há valor local: a tela pede o grid locator.
  await expect(page.getByTestId('drap-local')).toContainText('—');
  await expect(drap).toContainText('Informe o grid locator');
  await expect(drap).toContainText('13,7 MHz');
  await expect(drap).toContainText('NOAA SWPC');

  const { largura, altura } = await page.evaluate(() => ({
    largura: document.documentElement.scrollWidth,
    altura: document.documentElement.scrollHeight,
  }));
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});
