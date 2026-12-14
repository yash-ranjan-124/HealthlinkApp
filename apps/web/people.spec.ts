import { test, expect, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test.beforeEach(async ({ page }) => {
  await page.route("**/me", (r) =>
    r.fulfill({ json: { account: "patient", csrf: "demo" } }),
  );
});
async function verify(page: Page, name: string) {
  await page.evaluate(() => document.fonts.ready);
  expect(
    await page.evaluate(() => document.body.scrollWidth <= window.innerWidth),
  ).toBe(true);
  expect(
    (await new AxeBuilder({ page }).analyze()).violations.map((v) => v.id),
  ).toEqual([]);
  if (process.env.GALLERY)
    await page.screenshot({
      path: "../../docs/screens/" + name + ".png",
      fullPage: true,
      animations: "disabled",
    });
}
test("PT03 compares stale profile and retains draft", async ({ page }) => {
  await page.setViewportSize({ width: 640, height: 880 });
  let profile = {
    display_name: "Alex Demo",
    language: "English",
    version: 1,
    conditions: [
      {
        entry_id: "demo",
        label: "Sample condition",
        source: "Self-reported",
        effective: "2025-01-02",
      },
    ],
  };
  await page.route("**/me/profile", (r) => {
    if (r.request().method() === "PATCH") {
      expect(r.request().headers()["x-csrf-token"]).toBe("demo");
      if (r.request().headers()["if-match"] === '"1"') {
        profile = { ...profile, version: 2, display_name: "Alex Morgan" };
        return r.fulfill({ status: 412 });
      }
      expect(r.request().headers()["if-match"]).toBe('"2"');
      profile = { ...profile, ...r.request().postDataJSON(), version: 3 };
    }
    return r.fulfill({ json: profile });
  });
  await page.goto("/health/history");
  await expect(page.getByText("Sample condition")).toBeVisible();
  await verify(page, "history");
  await page.getByLabel("Display name").fill("My draft");
  await page.getByText("Save profile").click();
  await expect(page.getByText(/Current name: Alex Morgan/)).toBeVisible();
  await expect(page.getByLabel("Display name")).toHaveValue("My draft");
  await page.getByText("Confirm my edits").click();
  await expect(page.getByText("Profile saved.")).toBeVisible();
});
test("PT04 directory filters and resets on mobile", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 740 });
  await page.route("**/staff", (r) =>
    r.fulfill({
      json: [
        {
          actor: "a",
          display_name: "Jordan Reed",
          kind: "coach",
          specialty: "Activity",
          available: true,
        },
        {
          actor: "b",
          display_name: "Sam Lee",
          kind: "provider",
          specialty: "Primary care",
          available: false,
        },
      ],
    }),
  );
  await page.goto("/care-team");
  await expect(page.getByText("Sam Lee")).toBeVisible();
  await verify(page, "directory");
  await page.getByLabel("Search name, role or specialty").fill("missing");
  await expect(page.getByText(/No matching staff/)).toBeVisible();
  await page.getByText("Clear filters").click();
  await expect(page.getByText("Jordan Reed")).toBeVisible();
});
test("AD01 creates and revokes a synthetic invitation", async ({ page }) => {
  await page.setViewportSize({ width: 620, height: 760 });
  await page.route("**/me", (r) =>
    r.fulfill({ json: { account: "staff", csrf: "demo" } }),
  );
  let created = false,
    revoked = false;
  await page.route("**/admin/invitations", (r) => {
    if (r.request().method() === "POST") {
      created = true;
      return r.fulfill({ status: 201, json: "demo" });
    }
    return r.fulfill({
      json: created
        ? [
            {
              invite_id: "demo",
              email: "coach@example.invalid",
              kind: "coach",
              expires_at: "2030-01-01",
              revoked,
            },
          ]
        : [],
    });
  });
  await page.route("**/admin/invitations/demo", (r) => {
    revoked = true;
    return r.fulfill({ status: 204 });
  });
  await page.goto("/admin/people");
  await page.getByLabel("Test email").fill("coach@example.invalid");
  await page.getByText("Create invitation").click();
  await expect(page.getByText("coach@example.invalid")).toBeVisible();
  await page.mouse.move(0, 0);
  await verify(page, "invitations");
  await page.getByText("Revoke invitation").click();
  await expect(page.getByText(/Revoked/)).toBeVisible();
});
test("PT03 denied access hides form", async ({ page }) => {
  await page.route("**/me/profile", (r) => r.fulfill({ status: 403 }));
  await page.goto("/health/history");
  await expect(page.getByText(/Access denied/)).toBeVisible();
  await expect(page.getByLabel("Display name")).toHaveCount(0);
});
