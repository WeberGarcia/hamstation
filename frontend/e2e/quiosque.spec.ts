// SPDX-License-Identifier: GPL-3.0-or-later
// Modo quiosque e teclado na tela (Fase 7a): a tela de 7" não tem teclado físico.
import { expect, test, type Page } from "@playwright/test";

const QUIOSQUE = "http://127.0.0.1:8765/?quiosque=1#/mmdvm";
const NORMAL = "http://127.0.0.1:8765/#/mmdvm";

async function teclar(page: Page, rotulo: string) {
  await page
    .getByTestId("teclado-tela")
    .getByRole("button", { name: rotulo, exact: true })
    .click();
}

test("no quiosque, tocar num campo abre o teclado na tela", async ({
  page,
}) => {
  await page.goto(QUIOSQUE);
  await expect(page.locator("html")).toHaveClass(/quiosque/);
  await page.getByRole("tab", { name: "Acesso" }).click();
  const nome = page.getByTestId("acesso-nome");
  await nome.click();
  const teclado = page.getByTestId("teclado-tela");
  await expect(teclado).toBeVisible();
  for (const t of ["a", "d", "m", "i", "n"]) await teclar(page, t);
  await expect(nome).toHaveValue("admin");
  await expect(nome).toBeFocused();
  await teclar(page, "Apagar");
  await expect(nome).toHaveValue("admi");
  await teclar(page, "Maiúsculas");
  await teclar(page, "X");
  await teclar(page, "Números e símbolos");
  await teclar(page, "7");
  await expect(nome).toHaveValue("admiX7");

  // Senha: o teclado digita no campo, e o OK envia o formulário.
  await page.getByTestId("acesso-senha").click();
  for (const t of ["a", "b", "c"]) await teclar(page, t);
  await page.getByTestId("acesso-repetir").click();
  await teclar(page, "x");
  await teclar(page, "Confirmar");
  await expect(page.getByTestId("acesso-erro")).toContainText("não conferem");

  await teclar(page, "Fechar o teclado");
  await expect(teclado).toBeHidden();
  // O teclado cabe na tela de 1024×600.
  const largura = await page.evaluate(
    () => document.documentElement.scrollWidth,
  );
  expect(largura).toBeLessThanOrEqual(1024);
});

test("fora do quiosque, com mouse, o teclado na tela não aparece", async ({
  page,
}) => {
  await page.goto(NORMAL);
  await page.getByRole("tab", { name: "Acesso" }).click();
  await page.getByTestId("acesso-nome").click();
  await expect(page.getByTestId("teclado-tela")).toHaveCount(0);
});
