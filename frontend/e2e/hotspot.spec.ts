// SPDX-License-Identifier: GPL-3.0-or-later
// Hotspot (Fase 6b/6c): parada rápida, login, tabela de faixas, liberação do
// TX em duas etapas e auditoria, com o adaptador simulado do MMDVM (seção 16.5).
import { expect, test, type Page } from '@playwright/test';

const HOTSPOT = 'http://127.0.0.1:8775/#/mmdvm';

test.describe.configure({ mode: 'serial' });

async function aba(page: Page, nome: string) {
  await page.getByRole('tab', { name: nome }).click();
}

/** Segura o botão de confirmação do diálogo (ações críticas, seção 18). */
async function segurar(page: Page, rotulo: string) {
  await page.getByRole('button', { name: `${rotulo} (mantenha pressionado)` }).hover();
  await page.mouse.down();
  await page.waitForTimeout(1900);
  await page.mouse.up();
}

test('visitante vê o TX bloqueado e para o hotspot na tela da estação', async ({ page }) => {
  await page.goto(HOTSPOT);
  await aba(page, 'Transmissão');
  await expect(page.getByTestId('tx-situacao')).toContainText('Bloqueado');
  await expect(page.getByTestId('tx-motivo')).toContainText('ainda não configurou');
  await expect(page.getByTestId('tx-precisa-admin')).toBeVisible();
  // O simulado começa rodando: o aviso de perigo e a parada rápida aparecem.
  const parar = page.getByTestId('parar-hotspot');
  await expect(parar.first()).toBeVisible();
  await parar.first().click();
  await expect(page.getByText('Hotspot parado: o MMDVMHost não transmite mais.')).toBeVisible();
  await expect(page.getByTestId('hotspot-tx')).toContainText('MMDVMHost parado', {
    timeout: 15_000,
  });
  await expect(page.getByTestId('parar-hotspot')).toHaveCount(0);
});

test('cria o administrador, confere as faixas e libera o TX em duas etapas', async ({ page }) => {
  // Fluxo longo: dois botões de segurar e o estado dos serviços chega a cada 5 s.
  test.setTimeout(120_000);
  await page.goto(HOTSPOT);
  await aba(page, 'Acesso');
  await page.getByTestId('acesso-nome').fill('admin');
  await page.getByTestId('acesso-senha').fill('senha-curta');
  await page.getByTestId('acesso-repetir').fill('outra-senha');
  await page.getByTestId('acesso-entrar').click();
  await expect(page.getByTestId('acesso-erro')).toContainText('não conferem');
  await page.getByTestId('acesso-senha').fill('senha-bem-forte-1');
  await page.getByTestId('acesso-repetir').fill('senha-bem-forte-1');
  await page.getByTestId('acesso-entrar').click();
  await expect(page.getByTestId('acesso-usuario')).toContainText('admin');
  await expect(page.getByTestId('acesso-usuario')).toContainText('administrador');

  await aba(page, 'Transmissão');
  await expect(page.getByTestId('faixas-validacao')).toContainText('Ainda não conferida');

  // Plano da Anatel (ADR 0007): 138 canais, IVG e repetidora.
  await expect(page.getByTestId('plano-canais')).toContainText('138 canais');

  // Sem liberação anterior, o indicativo vem do cadastro da estação (R14).
  await expect(page.getByTestId('tx-indicativo')).toHaveValue('PY2TESTE');

  // Importa do arquivo do MMDVMHost: o par 434,2/439,2 é o canal 8 de repetidora em 70 cm.
  await page.getByTestId('tx-importar').click();
  await expect(page.getByTestId('tx-modo-duplex')).toHaveAttribute('aria-checked', 'true');
  await expect(page.getByTestId('tx-faixa-70 cm')).toHaveAttribute('aria-checked', 'true');
  await expect(page.getByTestId('tx-canal')).toHaveValue('434200000-439200000');
  await expect(page.getByTestId('tx-importado')).toContainText('duplex');
  // Duplex é repetidora: as regras do Ato 3448/2026 aparecem, atendidas no arquivo de exemplo.
  await expect(page.getByTestId('regras-repetidora').locator('li')).toHaveCount(6);
  await expect(page.getByTestId('regras-repetidora').locator('li.falta')).toHaveCount(0);
  await page.getByTestId('tx-classe-A').click();
  await expect(page.getByTestId('tx-conferir')).toBeDisabled();
  await page.getByTestId('tx-responsavel').check();

  // Sem a tabela conferida, o servidor recusa.
  await page.getByTestId('tx-conferir').click();
  await expect(page.getByText('tabela de faixas ainda não foi validada')).toBeVisible();

  await page.getByRole('button', { name: 'Conferi com a regulamentação' }).click();
  await page.getByRole('button', { name: 'Conferi', exact: true }).click();
  await expect(page.getByTestId('faixas-validacao')).toContainText('Conferida');

  // Simplex: só canais de IVG. Ao trocar o modo, a escolha do canal se apaga.
  await page.getByTestId('tx-modo-simplex').click();
  await expect(page.getByTestId('tx-conferir')).toBeDisabled();
  await page.getByTestId('tx-faixa-70 cm').click();
  await expect(page.getByTestId('tx-canal').locator('option:not([disabled])')).toHaveCount(6);
  await page.getByTestId('tx-faixa-2 m').click();
  await expect(page.getByTestId('tx-canal').locator('option:not([disabled])')).toHaveCount(13);

  // De volta ao canal 8 de repetidora em 70 cm.
  await page.getByTestId('tx-modo-duplex').click();
  await page.getByTestId('tx-faixa-70 cm').click();
  await page.getByTestId('tx-canal').selectOption('434200000-439200000');
  await expect(page.getByTestId('tx-canal-escolhido')).toContainText('canal 8 de repetidora');
  await page.getByTestId('tx-conferir').click();
  await expect(page.getByTestId('tx-mudancas')).toContainText('439,2000 MHz');
  await expect(page.getByText(/⚠ duplex é estação repetidora.*Ato 3448\/2026/)).toBeVisible();
  await segurar(page, 'Liberar');
  await expect(page.getByTestId('tx-situacao')).toContainText('Liberado');
  await expect(page.getByTestId('hotspot-tx')).toContainText('TX liberado', { timeout: 15_000 });

  // Iniciar também pede para segurar.
  await page.getByRole('button', { name: 'Iniciar hotspot' }).click();
  await segurar(page, 'Iniciar');
  await expect(page.getByTestId('parar-hotspot').first()).toBeVisible({ timeout: 15_000 });
  // Com login, TX liberado e o botão de parar, tudo ainda cabe na largura da tela.
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    1024,
  );

  // A auditoria registra o que foi feito e o que foi recusado.
  await aba(page, 'Auditoria');
  const itens = page.getByTestId('auditoria-item');
  await expect(itens.filter({ hasText: 'Parada rápida' })).toHaveCount(1);
  await expect(itens.filter({ hasText: 'TX liberado' })).toHaveCount(1);
  await expect(itens.filter({ hasText: 'Hotspot iniciado' })).toHaveCount(1);
  await expect(itens.filter({ hasText: 'recusado' }).first()).toBeVisible();
  // Nenhuma senha aparece.
  expect(await page.content()).not.toContain('senha-bem-forte-1');

  // Bloquear de volta.
  await aba(page, 'Transmissão');
  await page.getByRole('button', { name: 'Bloquear TX' }).click();
  await page.getByRole('button', { name: 'Bloquear', exact: true }).click();
  await expect(page.getByTestId('tx-situacao')).toContainText('Bloqueado');
});

test('a aba de transmissão cabe na tela de 7 polegadas', async ({ page }) => {
  await page.goto(HOTSPOT);
  await aba(page, 'Transmissão');
  await expect(page.getByTestId('tx-situacao')).toBeVisible();
  const { largura, altura } = await page.evaluate(() => ({
    largura: document.documentElement.scrollWidth,
    altura: document.documentElement.scrollHeight,
  }));
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});
