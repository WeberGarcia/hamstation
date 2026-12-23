// SPDX-License-Identifier: GPL-3.0-or-later
import { expect, test } from "@playwright/test";

const URL = "http://127.0.0.1:8765/";

test("tema claro é aplicado, avisa e continua após recarregar", async ({
  page,
}) => {
  await page.goto(`${URL}#/configuracoes`);
  await expect(page.locator("html")).toHaveAttribute("data-tema", "escuro");
  await page.getByRole("radio", { name: /Claro/ }).click();
  await expect(page.locator("html")).toHaveAttribute("data-tema", "claro");
  await expect(page.getByText("Tema claro aplicado")).toBeVisible();
  const fundo = await page.evaluate(
    () => getComputedStyle(document.body).backgroundColor,
  );
  expect(fundo).toBe("rgb(238, 242, 247)");

  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-tema", "claro");
  await expect(page.getByRole("radio", { name: /Claro/ })).toHaveAttribute(
    "aria-checked",
    "true",
  );
});

test("tema automático segue o sistema", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto(`${URL}#/configuracoes`);
  await page
    .getByRole("radiogroup", { name: "Tema" })
    .getByRole("radio", { name: /Automático/ })
    .click();
  await expect(page.locator("html")).toHaveAttribute("data-tema", "claro");
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(page.locator("html")).toHaveAttribute("data-tema", "escuro");
});

test("restaurar preferências pede confirmação e pode ser cancelado", async ({
  page,
}) => {
  await page.goto(`${URL}#/configuracoes`);
  await page.getByRole("radio", { name: /Claro/ }).click();
  await page
    .getByRole("button", { name: "Restaurar preferências desta tela" })
    .click();

  const dialogo = page.getByRole("alertdialog", {
    name: "Restaurar preferências?",
  });
  await expect(dialogo).toBeVisible();
  await dialogo.getByRole("button", { name: "Cancelar" }).click();
  await expect(dialogo).toBeHidden();
  await expect(page.locator("html")).toHaveAttribute("data-tema", "claro");

  await page
    .getByRole("button", { name: "Restaurar preferências desta tela" })
    .click();
  await dialogo.getByRole("button", { name: "Restaurar" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-tema", "escuro");
  await expect(
    page.getByText("Preferências desta tela restauradas"),
  ).toBeVisible();
});

test("fontes de dados mostram o estado de cada fonte", async ({ page }) => {
  await page.goto(URL);
  await page.getByRole("button", { name: "Ver fontes de dados" }).click();
  await expect(page).toHaveURL(/#\/fontes$/);
  await expect(
    page.getByRole("heading", { name: "Fontes de dados" }),
  ).toBeVisible();
  const linhas = page.getByRole("row");
  await expect(linhas.filter({ hasText: "Computador local" })).toContainText(
    "Funcionando",
  );
  await expect(linhas.filter({ hasText: "Teste de conexão" })).toBeVisible();
  // A página não ultrapassa a largura da tela de 7".
  const largura = await page.evaluate(
    () => document.documentElement.scrollWidth,
  );
  expect(largura).toBeLessThanOrEqual(1024);
});

test("fontes não aparecem na grade do menu, só pelas configurações", async ({
  page,
}) => {
  await page.goto(URL);
  await page.getByRole("button", { name: "Abrir menu" }).click();
  const menu = page.getByRole("dialog", { name: "Menu principal" });
  await expect(
    menu.getByRole("button", { name: /Fontes de dados/ }),
  ).toHaveCount(0);
  await menu.getByRole("button", { name: /Configurações/ }).click();
  await page.getByRole("button", { name: /Fontes de dados/ }).click();
  await expect(
    page.getByRole("heading", { name: "Fontes de dados" }),
  ).toBeVisible();
});
