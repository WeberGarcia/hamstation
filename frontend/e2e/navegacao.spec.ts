// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test } from '@playwright/test';

const URL = 'http://127.0.0.1:8765/';

test('menu mostra todos os módulos com alvos de toque grandes', async ({ page }) => {
  await page.goto(URL);
  await page.getByRole('button', { name: 'Abrir menu' }).click();
  const menu = page.getByRole('dialog', { name: 'Menu principal' });
  const botoes = menu.getByRole('button');
  await expect(botoes).toHaveCount(11);
  for (const botao of await botoes.all()) {
    const caixa = await botao.boundingBox();
    expect(caixa!.height).toBeGreaterThanOrEqual(48);
    expect(caixa!.width).toBeGreaterThanOrEqual(48);
  }
  // O menu inteiro cabe na tela de 7", sem rolagem.
  const largura = await page.evaluate(() => document.documentElement.scrollWidth);
  const altura = await page.evaluate(() => document.documentElement.scrollHeight);
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});

test('abrir um módulo futuro avisa que ainda não existe e permite voltar', async ({ page }) => {
  await page.goto(URL);
  await page.getByRole('button', { name: 'Abrir menu' }).click();
  await page.getByRole('dialog').getByRole('button', { name: /Repetidoras/ }).click();
  await expect(page).toHaveURL(/#\/repetidoras$/);
  await expect(page.getByRole('heading', { name: 'Repetidoras' })).toBeVisible();
  await expect(page.getByText('Este módulo ainda não está disponível.')).toBeVisible();
  await page.getByRole('button', { name: 'Voltar ao painel' }).click();
  await expect(page.getByRole('region', { name: 'Estação' })).toBeVisible();
});

test('endereço direto abre o módulo e o voltar do navegador funciona', async ({ page }) => {
  await page.goto(`${URL}#/repetidoras`);
  await expect(page.getByRole('heading', { name: 'Repetidoras' })).toBeVisible();
  await page.goto(`${URL}#/mmdvm`);
  await expect(page.getByTestId('mmdvm-leitura')).toBeVisible();
  await page.goBack();
  await expect(page.getByRole('heading', { name: 'Repetidoras' })).toBeVisible();
});

test('Esc fecha o menu', async ({ page }) => {
  await page.goto(URL);
  await page.getByRole('button', { name: 'Abrir menu' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('endereço desconhecido cai no painel', async ({ page }) => {
  await page.goto(`${URL}#/nao-existe`);
  await expect(page.getByRole('region', { name: 'Estação' })).toBeVisible();
});
