// SPDX-License-Identifier: GPL-3.0-or-later
// Hotspot MMDVM (Fase 6, entrega 6a): painel lido do MMDVMHost, só leitura.
import { expect, test } from '@playwright/test';

const COM_LOG = 'http://127.0.0.1:8771/#/mmdvm';
const DEMO = 'http://127.0.0.1:8766/#/mmdvm';
const SEM_HOST = 'http://127.0.0.1:8765/#/mmdvm';

test('lê o log do MMDVMHost: slots separados, últimas transmissões e configuração', async ({
  page,
}) => {
  await page.goto(COM_LOG);
  await expect(page.getByTestId('mmdvm-leitura')).toHaveText('Lendo o log do MMDVMHost');
  await expect(page.getByTestId('mmdvm-frequencias')).toContainText('434,2000');
  await expect(page.getByTestId('mmdvm-frequencias')).toContainText('439,2000');
  await expect(page.getByTestId('mmdvm-frequencias')).toContainText('Duplex +5,0000 MHz');

  const slot1 = page.getByRole('region', { name: 'Slot 1 · DMR' });
  const slot2 = page.getByRole('region', { name: 'Slot 2 · DMR' });
  await expect(slot1).toContainText('Q2DEF');
  await expect(slot1).toContainText('TG 91');
  await expect(slot2).toContainText('Q3GHI');
  await expect(slot2).toContainText('ruim');

  await expect(page.getByTestId('mmdvm-ultima')).toHaveCount(10);
  const primeira = page.getByTestId('mmdvm-ultima').first();
  await expect(primeira).toContainText('tempo esgotado');
  await expect(page.getByTestId('mmdvm-ultima').filter({ hasText: 'Q1ABC' })).toContainText(
    'perda 2 %',
  );
  await expect(page.getByTestId('mmdvm-firmware')).toContainText('MMDVM_HS_Dual_Hat-v1.6.1');
  await expect(page.getByTestId('mmdvm-credito')).toContainText('só lê');
  // A barra inferior mostra os últimos ouvidos do hotspot.
  await expect(page.getByTestId('barra-ouvidos')).toContainText('Q2DEF TG 91');

  // Nada de senha no que chega à interface.
  const html = await page.content();
  expect(html).not.toContain('segredo-nao-pode-vazar');
});

test('demonstração: hotspot simulado identificado, com chamadas chegando', async ({ page }) => {
  await page.goto(DEMO);
  await expect(page.getByTestId('mmdvm-leitura')).toHaveText(
    'Hotspot simulado (modo demonstração)',
  );
  await expect(page.getByText('DEMONSTRAÇÃO', { exact: false }).first()).toBeVisible();
  await expect(page.getByTestId('mmdvm-credito')).toContainText('indicativos fictícios');
  await expect(page.locator('.canal.no-ar, [data-testid="mmdvm-ultima"]').first()).toBeVisible({
    timeout: 20_000,
  });
});

test('sem MMDVMHost no computador, explica e não inventa dados', async ({ page }) => {
  await page.goto(SEM_HOST);
  await expect(page.getByTestId('mmdvm-sem-host')).toContainText('HAMSTATION_MMDVM_LOG_DIR');
  await expect(page.getByTestId('mmdvm-ultima')).toHaveCount(0);
  await expect(page.getByTestId('barra-ouvidos')).toContainText(
    'MMDVMHost não encontrado neste computador',
  );
});

test('o painel cabe na tela de 7 polegadas sem rolagem', async ({ page }) => {
  await page.goto(COM_LOG);
  await expect(page.getByTestId('mmdvm-ultima').first()).toBeVisible();
  const { largura, altura } = await page.evaluate(() => ({
    largura: document.documentElement.scrollWidth,
    altura: document.documentElement.scrollHeight,
  }));
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});
