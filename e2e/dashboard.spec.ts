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

test("buttons can be picked on a picture of the page", async ({ page }) => {
  test.setTimeout(90_000);
  await page.goto("/");
  await page.getByText("Pick buttons to check (optional)").click();
  // The page to picture is the dashboard itself, which needs no network.
  await page.getByLabel("Site to test").fill("http://localhost:5173");
  await page.getByRole("button", { name: "Take a picture" }).click();
  const box = page.getByRole("button", { name: /^\d+: Test, button$/ });
  await expect(box).toBeVisible({ timeout: 60_000 });
  await box.click();
  await page
    .getByLabel('What should "Test" do?')
    .fill("Start testing the site");
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await expect(
    page.getByRole("list", { name: "Buttons to check" }),
  ).toContainText("Test on phone: Start testing the site");
});
