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
