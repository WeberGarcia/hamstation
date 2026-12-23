// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test } from '@playwright/test';

const URL = 'http://127.0.0.1:8765/';

// Os testes mexem no mesmo histórico do servidor: rodam em sequência.
test.describe.configure({ mode: 'serial' });

test('alerta de teste aparece na hora, conta como não lido e pode ser lido', async ({
  page,
  request,
}) => {
  // Como a tela da estação: os ajustes sem login exigem o cabeçalho X-Estacao (ADR 0006).
  await request.post(`${URL}api/v1/alertas/lidos`, { data: {}, headers: { 'X-Estacao': '1' } });
  await page.goto(`${URL}#/alertas`);
  await expect(page.getByRole('heading', { name: 'Alertas' })).toBeVisible();

  await page.getByRole('button', { name: 'Enviar alerta de teste' }).click();
  // Aviso rápido na tela, vindo pelo WebSocket.
  await expect(page.locator('.avisos').getByText('Alerta de teste')).toBeVisible();
  const historico = page.getByRole('region', { name: 'Histórico de alertas' });
  await expect(historico.getByText('Alerta de teste').first()).toBeVisible();
  await expect(page.getByRole('tab', { name: 'Não lidos (1)' })).toBeVisible();
  // Contador no botão do menu.
  await expect(page.getByTitle('Alertas não lidos')).toHaveText('1');

  await historico.getByRole('button', { name: 'Marcar como lido' }).first().click();
  await expect(page.getByTitle('Alertas não lidos')).toHaveCount(0);
  await page.getByRole('tab', { name: /Não lidos/ }).click();
  await expect(historico.getByText('Nenhum alerta por ler.')).toBeVisible();
});

test('categorias de segurança ficam sempre ativas', async ({ page }) => {
  await page.goto(`${URL}#/alertas`);
  for (const nome of ['Transmissão do hotspot', 'Proteção da estação']) {
    const chave = page.getByRole('switch', { name: nome });
    await expect(chave).toBeDisabled();
    await expect(chave).toHaveAttribute('aria-checked', 'true');
  }
  await expect(page.getByRole('switch', { name: 'Conectividade' })).toBeEnabled();
});

test('preferências de alertas são salvas no servidor', async ({ page }) => {
  await page.goto(`${URL}#/alertas`);
  const salvar = page.getByRole('button', { name: 'Salvar' });
  await expect(salvar).toBeDisabled();

  await page.getByRole('switch', { name: 'Horário de silêncio' }).click();
  await page.locator('input[type="time"]').first().fill('23:00');
  await page.getByRole('switch', { name: 'Satélites' }).click();
  await salvar.click();
  await expect(page.getByText('Preferências de alertas salvas')).toBeVisible();

  await page.reload();
  await expect(page.getByRole('switch', { name: 'Horário de silêncio' })).toHaveAttribute(
    'aria-checked',
    'true',
  );
  await expect(page.locator('input[type="time"]').first()).toHaveValue('23:00');
  await expect(page.getByRole('switch', { name: 'Satélites' })).toHaveAttribute(
    'aria-checked',
    'false',
  );

  // Volta ao padrão para não afetar outros testes.
  await page.getByRole('switch', { name: 'Horário de silêncio' }).click();
  await page.getByRole('switch', { name: 'Satélites' }).click();
  await salvar.click();
  await expect(salvar).toBeDisabled();
});

test('a central cabe na tela de 7"', async ({ page }) => {
  await page.goto(`${URL}#/alertas`);
  await expect(page.getByRole('heading', { name: 'Alertas' })).toBeVisible();
  const largura = await page.evaluate(() => document.documentElement.scrollWidth);
  const altura = await page.evaluate(() => document.documentElement.scrollHeight);
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});
