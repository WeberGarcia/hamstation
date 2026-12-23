// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test, type Page } from '@playwright/test';

// O cluster falso (e2e/cluster_falso.py) pede o login, manda 6 spots e
// depois um novo a cada 3 s. Os indicativos são inventados.
const URL = 'http://127.0.0.1:8765/';

/** Linhas da tabela cujo indicativo é exatamente `indicativo` (K1ABC ≠ HK1ABC). */
function linhas(page: Page, indicativo: string) {
  return page
    .getByRole('region', { name: 'Spots de DX' })
    .getByTestId('spot')
    .filter({ has: page.getByRole('cell', { name: indicativo, exact: true }) });
}

test('DX Monitor mostra a conexão e os spots ao vivo', async ({ page }) => {
  await page.goto(`${URL}#/dx`);
  await expect(page.getByTestId('dx-conexao')).toHaveText('Conectado a 127.0.0.1:8769');

  const lista = page.getByRole('region', { name: 'Spots de DX' });
  await expect(lista.getByTestId('spot').first()).toBeVisible();
  const linhaK1 = linhas(page, 'K1ABC').first();
  await expect(linhaK1).toContainText('14.025,0');
  await expect(linhaK1).toContainText('20m');
  await expect(linhaK1).toContainText('CW');

  // Chega um spot novo pelo WebSocket sem recarregar a página.
  const antes = await lista.getByTestId('spot').count();
  await expect
    .poll(async () => lista.getByTestId('spot').count(), { timeout: 10_000 })
    .toBeGreaterThan(antes);
  await expect(page.getByTestId('dx-ultima-hora')).not.toHaveText('0');

  const { largura, altura } = await page.evaluate(() => ({
    largura: document.documentElement.scrollWidth,
    altura: document.documentElement.scrollHeight,
  }));
  expect(largura).toBeLessThanOrEqual(1024);
  expect(altura).toBeLessThanOrEqual(600);
});

test('spots mostram o país e os filtros escondem o que não interessa', async ({ page }) => {
  await page.goto(`${URL}#/dx`);
  const lista = page.getByRole('region', { name: 'Spots de DX' });
  const linhaK1 = linhas(page, 'K1ABC').first();
  await expect(linhaK1).toContainText('United States');
  await expect(linhaK1).toContainText('NA');

  // Só 40 m: some o spot de 20 m.
  await page.getByTestId('filtro-faixas').click();
  await page.getByRole('group', { name: 'Bandas' }).getByRole('button', { name: '40m' }).click();
  await page.getByRole('button', { name: 'Pronto' }).click();
  await expect(page.getByTestId('filtro-faixas')).toContainText('40m');
  await expect(linhas(page, 'K1ABC')).toHaveCount(0);
  await expect(linhas(page, 'LU1ABC').first()).toBeVisible();

  // O filtro fica guardado ao recarregar a página.
  await page.reload();
  await expect(page.getByTestId('filtro-faixas')).toContainText('40m');
  await page.getByRole('button', { name: 'Limpar' }).click();
  await expect(page.getByTestId('filtro-faixas')).toContainText('todos');
  await expect(linhas(page, 'K1ABC').first()).toBeVisible();
});

test('quem me ouviu mostra os skimmers que ouviram a estação', async ({ page }) => {
  await page.goto(`${URL}#/dx`);
  // O skimmer europeu ouvindo outra estação foi descartado; os que ouviram PY2TESTE ficam.
  await expect(linhas(page, 'PY2TESTE').first()).toBeVisible();
  await expect(linhas(page, 'OH1XYZ')).toHaveCount(0);

  await page.getByRole('tab', { name: 'Quem me ouviu' }).click();
  const lista = page.getByRole('region', { name: 'Quem ouviu você' });
  await expect(lista.getByTestId('ouvinte').first()).toBeVisible();
  const dl = lista.getByTestId('ouvinte').filter({ hasText: 'DL1XX' }).first();
  await expect(dl).toContainText('EU');
  await expect(dl).toContainText('14 dB');
  await expect(dl).toContainText('RBN');
  await expect(page.getByTestId('ouvido-40m')).toContainText('+21 dB');
});

test('atividade por banda mostra o mapa de calor', async ({ page }) => {
  await page.goto(`${URL}#/dx`);
  await page.getByRole('tab', { name: 'Atividade' }).click();
  await expect(page.getByRole('img', { name: /Mapa de calor/ })).toBeVisible();
  await expect(page.getByTestId('total-20m')).not.toHaveText('0');
  await page.getByRole('radio', { name: '24 h' }).click();
  await expect(page.getByRole('radio', { name: '24 h' })).toHaveAttribute('aria-checked', 'true');
  await expect(page.getByTestId('total-20m')).not.toHaveText('0');
  const { altura } = await page.evaluate(() => ({ altura: document.documentElement.scrollHeight }));
  expect(altura).toBeLessThanOrEqual(600);
  // Volta para a aba Spots para não afetar os outros testes.
  await page.getByRole('tab', { name: 'Spots' }).click();
});

test('procurados destacam o spot, avisam na central e aparecem no mapa', async ({ page, request }) => {
  test.setTimeout(90_000);
  await page.goto(`${URL}#/dx`);
  await page.getByRole('tab', { name: 'Procurados' }).click();
  await page.getByTestId('novo-indicativo').fill('k1abc');
  await page.getByRole('region', { name: 'Indicativos procurados' }).getByRole('button', { name: 'Adicionar' }).click();
  await expect(page.getByTestId('lista-indicativos')).toContainText('K1ABC');
  await page.getByTestId('novo-pais').fill('japa');
  await page.getByRole('option', { name: 'Japan' }).click();
  await expect(page.getByTestId('lista-paises')).toContainText('Japan');
  await page.getByTestId('salvar-procurados').click();
  await expect(page.getByTestId('salvar-procurados')).toBeDisabled();
  const caixa = await page.getByRole('region', { name: 'Opções dos alertas de DX' }).boundingBox();
  expect(caixa!.x + caixa!.width).toBeLessThanOrEqual(1024);
  expect(caixa!.y + caixa!.height).toBeLessThanOrEqual(600);

  await page.getByRole('tab', { name: 'Spots' }).click();
  await expect(linhas(page, 'K1ABC').first()).toHaveClass(/procurado/);
  await expect(linhas(page, 'LU1ABC').first()).not.toHaveClass(/procurado/);

  // O cluster falso repete K1ABC a cada ciclo: chega o alerta da categoria DX.
  await expect
    .poll(
      async () => {
        const alertas = await (await request.get(`${URL}api/v1/alertas`)).json();
        return alertas.map((a: { titulo: string }) => a.titulo);
      },
      { timeout: 60_000 },
    )
    .toContain('K1ABC no ar em 20m');
  const alertas = await (await request.get(`${URL}api/v1/alertas`)).json();
  expect(alertas.some((a: { titulo: string }) => a.titulo.startsWith('Você foi spotado'))).toBe(true);

  // No mapa: pontos dos spots, com o procurado marcado.
  await page.goto(`${URL}#/propagacao`);
  await page.getByRole('tab', { name: 'Mapa' }).click();
  await expect(page.getByTestId('spot-mapa').first()).toBeVisible();
  await expect(page.getByTestId('mapa-mundi')).toContainText('★ K1ABC');
  await page.getByTestId('mostrar-spots').click();
  await expect(page.getByTestId('spot-mapa')).toHaveCount(0);
  await page.getByTestId('mostrar-spots').click();

  // Limpa para não afetar os outros testes.
  await request.put(`${URL}api/v1/dx/procurados`, { data: {}, headers: { 'X-Estacao': '1' } });
});
