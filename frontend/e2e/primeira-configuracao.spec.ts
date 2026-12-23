// SPDX-License-Identifier: GPL-3.0-or-later
// Assistente de primeira configuração (R13): instalação nova, sem cadastro.
import { expect, test } from '@playwright/test';

const NOVA = 'http://127.0.0.1:8776/';

test.describe.configure({ mode: 'serial' });

test('instalação nova não sai no nome de ninguém e pede a configuração', async ({ page }) => {
  await page.goto(NOVA);
  await expect(page.getByTestId('primeira-configuracao')).toBeVisible();
  await expect(page.getByText('Não configurada')).toBeVisible();
  expect(await page.content()).not.toContain('PY2TESTE');
});

test('cadastra estação, localização e administrador na tela da estação', async ({ page }) => {
  await page.goto(NOVA);
  await page.getByTestId('config-avancar').click();

  // Estação: sem os campos obrigatórios, não avança.
  await page.getByTestId('config-avancar').click();
  await expect(page.getByText('Informe o nome do operador.')).toBeVisible();
  await page.getByTestId('cad-operador').fill('Maria Souza');
  await page.getByTestId('cad-indicativo').fill('pu1abc');
  await page.getByTestId('cad-classe-C').click();
  await page.getByTestId('config-avancar').click();

  // Localização pela busca de cidade.
  await page.getByTestId('cad-busca').fill('Guarapari');
  await page.getByTestId('cad-buscar').click();
  await page.getByTestId('cad-resultados').getByRole('button', { name: /Guarapari\s/ }).click();
  await expect(page.getByTestId('cad-cidade')).toHaveValue('Guarapari');
  await expect(page.getByTestId('cad-estado')).toHaveValue('Espírito Santo');
  await expect(page.getByTestId('cad-grid')).toHaveValue('GG99sh');
  await page.getByTestId('config-avancar').click();

  // Hotspot (opcional).
  await page.getByTestId('cad-dmr').fill('7241234');
  await page.getByTestId('config-avancar').click();

  // Administrador.
  await page.getByTestId('config-admin-nome').fill('maria');
  await page.getByTestId('config-admin-senha').fill('senha-bem-forte-1');
  await page.getByTestId('config-admin-repetir').fill('outra-senha-123');
  await page.getByTestId('config-avancar').click();
  await expect(page.getByText('As senhas não conferem.')).toBeVisible();
  await page.getByTestId('config-admin-repetir').fill('senha-bem-forte-1');
  await page.getByTestId('config-avancar').click();

  await expect(page.getByTestId('config-revisao')).toContainText('PU1ABC');
  await expect(page.getByTestId('config-revisao')).toContainText('Guarapari, Espírito Santo');
  await page.getByTestId('config-concluir').click();

  // O painel abre com o cadastro novo, sem reiniciar.
  await expect(page.getByTestId('primeira-configuracao')).toHaveCount(0);
  await expect(page.locator('.barra .indicativo, .indicativo').first()).toContainText('PU1ABC');
  expect(await page.content()).not.toContain('senha-bem-forte-1');
});

test('o administrador edita o cadastro em Configurações', async ({ page }) => {
  await page.goto(`${NOVA}#/mmdvm`);
  await page.getByRole('tab', { name: 'Acesso' }).click();
  if (await page.getByTestId('acesso-nome').isVisible()) {
    await page.getByTestId('acesso-nome').fill('maria');
    await page.getByTestId('acesso-senha').fill('senha-bem-forte-1');
    await page.getByTestId('acesso-entrar').click();
  }
  await expect(page.getByTestId('acesso-usuario')).toContainText('maria');
  await page.goto(`${NOVA}#/configuracoes`);
  await page.getByTestId('estacao-editar').click();
  await page.getByTestId('cad-cidade').fill('Vitória');
  await page.getByTestId('estacao-salvar').click();
  await expect(page.getByTestId('estacao-edicao')).toHaveCount(0);
  await expect(page.getByText('Vitória, Espírito Santo')).toBeVisible();
});
