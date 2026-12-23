import { expect, test } from "@playwright/test";

test("the dashboard shows a run's findings and screenshots", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "UI testing agent" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Broken links" }),
  ).toBeVisible();
  await expect(page.getByAltText("Screenshot of home-phone")).toBeVisible();
});

test("a finding can be dismissed as a false positive and restored", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByLabel("Site to test")).toBeVisible();
  await expect(page.getByRole("radio", { name: "All" })).toBeVisible();
  const dismissed = page.getByRole("region", {
    name: "Dismissed as false positives",
  });
  await expect(dismissed).toContainText("Automatic checks: 0 of 1");
  await page.getByRole("button", { name: "Dismiss false positive" }).click();
  await expect(page.getByText("Nothing to fix.")).toBeVisible();
  await expect(dismissed).toContainText("Automatic checks: 1 of 1");
  await page.getByLabel("Show dismissed").check();
  await page.getByRole("button", { name: "Restore" }).click();
  await expect(dismissed).toContainText("Automatic checks: 0 of 1");
});

test("a finding's fix prompt can be copied", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto("/");
  await page.getByRole("button", { name: "Copy fix prompt" }).click();
  await expect(page.getByRole("button", { name: "Copied" })).toBeVisible();
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied).toContain("# Fix: Broken links");
  expect(copied).toContain("## Done when");
});

test("a dead button is marked on the page's picture and can be picked", async ({
  page,
}) => {
  await page.goto("/");
  const buttons = page.getByRole("region", { name: "Buttons" });
  await expect(buttons).toContainText("1 of 1 did nothing");
  await buttons
    .getByRole("button", { name: "1: Download all, button, does nothing" })
    .click();
  const check = buttons.getByRole("button", { name: "Check this button" });
  await expect(check).toBeDisabled();
  await buttons.getByLabel("What should it do?").fill("Download the photos");
  await expect(check).toBeEnabled();
});
