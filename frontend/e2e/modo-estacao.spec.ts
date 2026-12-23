// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test } from '@playwright/test';

const URL = 'http://127.0.0.1:8765/';

test('barra inferior mostra conexão, internet e atalhos com toque grande', async ({ page }) => {
  await page.goto(URL);
  const barra = page.locator('footer.barra-inferior');
  await expect(barra.getByText('Ao vivo')).toBeVisible();
  await expect(page.getByTestId('qualidade-internet')).toContainText(/ms · boa|sem conexão/);
  for (const nome of [/^Alertas/, 'Modo noturno', 'Descanso de tela']) {
    const caixa = await barra.getByRole('button', { name: nome }).boundingBox();
    expect(caixa!.height).toBeGreaterThanOrEqual(48);
  }
  // A tela principal continua cabendo em 1024×600.
  const altura = await page.evaluate(() => document.documentElement.scrollHeight);
  expect(altura).toBeLessThanOrEqual(600);
});

test('modo noturno liga pelo atalho e continua após recarregar', async ({ page }) => {
  await page.goto(URL);
  const botao = page.getByRole('button', { name: 'Modo noturno' });
  await botao.click();
  await expect(page.locator('html')).toHaveAttribute('data-noturno', 'sim');
  await expect(botao).toHaveAttribute('aria-pressed', 'true');
  const filtro = await page.evaluate(() => getComputedStyle(document.getElementById('app')!).filter);
  expect(filtro).toContain('brightness');
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-noturno', 'sim');
  await page.getByRole('button', { name: 'Modo noturno' }).click();
  await expect(page.locator('html')).not.toHaveAttribute('data-noturno', 'sim');
});

test('descanso de tela mostra o relógio e o toque volta sem acionar nada', async ({ page }) => {
  await page.goto(URL);
  await page.getByRole('button', { name: 'Descanso de tela' }).click();
  const descanso = page.getByRole('button', { name: /Toque para voltar/ });
  await expect(descanso).toBeVisible();
  await expect(page.getByTestId('descanso-hora')).toHaveText(/^\d{2}:\d{2}$/);
  // Toque no lugar onde fica o botão do menu: só acorda a tela, o menu não abre.
  await page.mouse.click(40, 30);
  await expect(descanso).toBeHidden();
  await expect(page.getByRole('dialog', { name: 'Menu principal' })).toHaveCount(0);
});

test('descanso automático depois do tempo sem toque', async ({ page }) => {
  await page.clock.install();
  await page.addInitScript(() =>
    localStorage.setItem('hamstation.preferencias', JSON.stringify({ descansoMin: 5 })),
  );
  await page.goto(URL);
  await expect(page.getByRole('region', { name: 'Estação' })).toBeVisible();
  await page.clock.runFor(4 * 60_000);
  await expect(page.getByRole('button', { name: /Toque para voltar/ })).toHaveCount(0);
  await page.clock.runFor(70_000);
  await expect(page.getByRole('button', { name: /Toque para voltar/ })).toBeVisible();
});

test('configurações da tela: brilho, noturno por horário e descanso', async ({ page }) => {
  await page.goto(`${URL}#/configuracoes`);
  const tela = page.getByRole('region', { name: 'Tela' });
  // No servidor de testes não há luz de fundo: o brilho é por software.
  await expect(tela.getByText(/não tem controle de luz de fundo/)).toBeVisible();
  await tela.getByRole('slider').fill('60');
  await expect(page.locator('html')).toHaveAttribute('data-escurecido', 'sim');

  await tela.getByRole('radio', { name: 'Por horário' }).click();
  await expect(tela.locator('input[type="time"]')).toHaveCount(2);
  await tela.getByRole('radio', { name: '15 min' }).click();

  const salvo = await page.evaluate(() => JSON.parse(localStorage.getItem('hamstation.preferencias')!));
  expect(salvo).toMatchObject({ brilhoSoftware: 60, noturno: 'horario', descansoMin: 15 });
  const largura = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(largura).toBeLessThanOrEqual(1024);
});
