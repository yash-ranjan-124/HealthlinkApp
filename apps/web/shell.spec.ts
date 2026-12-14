import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
for (const width of [320, 390, 768, 1280, 1440]) {
  test("workspace " + width, async ({ page }, info) => {
    await page.setViewportSize({ width, height: 800 });
    await page.route("**/health/ready", (route) =>
      route.fulfill({ json: { status: "ok" } }),
    );
    await page.goto("/");
    await expect(page.getByText("No data yet")).toBeVisible();
    await expect(page.getByRole("button", { name: "More" })).toBeInViewport();
    expect(
      await page.evaluate(() => document.body.scrollWidth),
    ).toBeLessThanOrEqual(width);
    const { violations } = await new AxeBuilder({ page }).analyze();
    await info.attach("accessibility", {
      body: JSON.stringify(violations),
      contentType: "application/json",
    });
    expect(violations.map((v) => [v.id, v.nodes.map((n) => n.target)])).toEqual(
      [],
    );
    await page.keyboard.press("Tab");
    await expect(page.getByLabel("Clinic")).toBeFocused();
    await page.keyboard.press("Tab");
    await page.keyboard.press("Tab");
    await page.keyboard.press("Tab");
    await page.keyboard.press("Enter");
    await expect(page.locator("h1")).toHaveText("Health");
    await page.getByLabel("Role").selectOption("Coach");
    await expect(page.locator("h1")).toHaveText("Queue");
    await page.getByLabel("Clinic").selectOption("West");
    await expect(page.getByText(/West clinic/)).toBeVisible();
  });
}
test("retry after outage", async ({ page }) => {
  await page.route("**/health/ready", (route) =>
    route.fulfill({ status: 503 }),
  );
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Retry" })).toBeVisible();
  await page.route("**/health/ready", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.getByText("No data yet")).toBeVisible();
});
