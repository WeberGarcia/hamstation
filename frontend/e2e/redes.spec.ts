// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test } from '@playwright/test';

// A BrandMeister falsa (porta 8773) envia chamadas com indicativos fictícios.
// Filtro padrão: DMR ID começando com 724 (Brasil) e o TG 724.
const URL = 'http://127.0.0.1:8765/';

test('redes digitais mostram os últimos ouvidos da BrandMeister', async ({ page }) => {
  await page.goto(`${URL}#/redes`);
  await expect(page.getByTestId('redes-estado')).toContainText('ao vivo');
  const ouvidos = page.getByTestId('redes-ouvido');
  await expect(ouvidos.filter({ hasText: 'Q1AAA' })).toBeVisible();
  await expect(ouvidos.filter({ hasText: 'Q1AAA' })).toContainText('Ana');
  await expect(ouvidos.filter({ hasText: 'Q4DDD' })).toBeVisible();
  // Fora do filtro (outro país/TG) e chamada de dados não aparecem.
  await expect(ouvidos.filter({ hasText: 'Q2BBB' })).toHaveCount(0);
  await expect(ouvidos.filter({ hasText: 'Q6FFF' })).toHaveCount(0);
  await expect(ouvidos.filter({ hasText: 'Q7GGG' })).toHaveCount(0);
  // Chamada sem fim ainda está no ar; o TG 724 aparece na atividade.
  await expect(page.getByTestId('redes-no-ar').filter({ hasText: 'Q3CCC' })).toBeVisible();
  await expect(page.getByTestId('redes-atividade').first()).toContainText('724');
  await expect(page.getByTestId('redes-credito')).toContainText('BrandMeister');
  await expect(page.getByTestId('redes-filtro')).toContainText('724');

  // Tudo cabe na tela de 7".
  const { largura, altura } = await page.evaluate(() => ({
    largura: document.documentElement.scrollWidth,
    altura: document.documentElement.scrollHeight,
  }));
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});

test('o filtro dos últimos ouvidos é salvo na estação', async ({ page, request }) => {
  await page.goto(`${URL}#/redes`);
  const ouvidos = page.getByTestId('redes-ouvido');
  await expect(ouvidos.filter({ hasText: 'Q4DDD' })).toBeVisible();

  await page.getByRole('button', { name: 'Filtro', exact: true }).click();
  const filtro = page.getByRole('region', { name: 'Filtro dos últimos ouvidos' });
  await filtro.getByLabel('Início do DMR ID (país)').fill('');
  await filtro.getByLabel('Talkgroups').fill('724');
  await filtro.getByRole('button', { name: 'Salvar' }).click();

  // Só o TG 724 fica: a chamada para o TG 72431 sai da lista.
  await expect(ouvidos.filter({ hasText: 'Q4DDD' })).toHaveCount(0);
  await expect(ouvidos.filter({ hasText: 'Q1AAA' })).toBeVisible();
  const prefs = await (await request.get(`${URL}api/v1/redes/preferencias`)).json();
  expect(prefs.prefixos_id).toEqual([]);
  expect(prefs.talkgroups).toEqual([724]);

  // Devolve o padrão para os outros testes.
  const resposta = await request.put(`${URL}api/v1/redes/preferencias`, {
    data: { prefixos_id: ['724'], talkgroups: [724], indicativos: [] },
    headers: { 'X-Estacao': '1' },
  });
  expect(resposta.ok()).toBeTruthy();
});
