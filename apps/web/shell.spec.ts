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

test("PT01 signed-out options and recovery", async ({ page }) => {
  await page.route("**/me", (route) => route.fulfill({ status: 401 }));
  await page.goto("/start");
  await expect(
    page.getByRole("link", { name: "Recover access" }),
  ).toHaveAttribute("href", "/auth/login?action=recover");
  await expect(page.getByRole("link", { name: "Sign in" })).toBeVisible();
  await expect(page.getByLabel("Clinic")).toHaveCount(0);
  expect(
    (await new AxeBuilder({ page }).analyze()).violations.map((v) => v.id),
  ).toEqual([]);
});
test("PT01 logout clears profile", async ({ page }) => {
  let guest = false;
  await page.route("**/me", (route) =>
    route.fulfill(
      guest
        ? { status: 401 }
        : { json: { account: "patient", csrf: "sample" } },
    ),
  );
  await page.route("**/auth/logout", (route) => {
    guest = route.request().headers()["x-csrf-token"] === "sample";
    return route.fulfill({ status: guest ? 204 : 403 });
  });
  await page.goto("/start");
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("link", { name: "Sign in" })).toBeVisible();
});

test("PT01 keeps a failed sign-out visible until retry succeeds", async ({
  page,
}) => {
  let guest = false;
  let attempts = 0;
  await page.route("**/me", (route) =>
    route.fulfill(
      guest ? { status: 401 } : { json: { account: "staff", csrf: "sample" } },
    ),
  );
  await page.route("**/auth/logout", (route) => {
    guest = ++attempts === 2;
    return route.fulfill({ status: guest ? 204 : 503 });
  });
  await page.goto("/start");
  const button = page.getByRole("button", { name: "Sign out" });
  await button.click();
  await expect(page.getByRole("alert")).toContainText("Sign-out failed");
  await button.click();
  await expect(page.getByRole("link", { name: "Sign in" })).toBeVisible();
});

test("PT01 rejects incomplete profile responses", async ({ page }) => {
  await page.route("**/me", (route) =>
    route.fulfill({ json: { account: "staff" } }),
  );
  await page.goto("/start");
  await expect(page.getByRole("alert")).toContainText("Sign-in is unavailable");
  await expect(page.getByRole("button", { name: "Sign out" })).toHaveCount(0);
});
