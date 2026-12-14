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
  await page.route("**/me/profile", (r) =>
    r.fulfill({ json: { conditions: [] } }),
  );
  await page.route("**/care-requests", (r) => r.fulfill({ json: [] }));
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

test("PT04 condition match, request and withdrawal", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 820 });
  await page.route("**/me/profile", (r) =>
    r.fulfill({
      json: {
        conditions: [
          { entry_id: "demo", label: "Activity", effective: "2026-01-01" },
        ],
      },
    }),
  );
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
      ],
    }),
  );
  await page.route("**/coach-search", (r) =>
    r.fulfill({
      json: [
        {
          coach: "a",
          display_name: "Jordan Reed",
          skill: "Activity",
          available: true,
        },
      ],
    }),
  );
  let status = "",
    posts = 0;
  await page.route("**/care-requests", (r) => {
    if (r.request().method() === "POST") {
      expect(r.request().postDataJSON()).toEqual({
        condition_id: "demo",
        coach: "a",
      });
      posts++;
      status = "pending";
      return r.fulfill({ status: 201, json: "req" });
    }
    return r.fulfill({
      json: status
        ? [
            {
              request_id: "req",
              skill: "Activity",
              display_name: "Jordan Reed",
              status,
              reason: null,
            },
          ]
        : [],
    });
  });
  await page.route("**/care-requests/req/withdraw", (r) => {
    status = "withdrawn";
    return r.fulfill({ status: 204 });
  });
  await page.goto("/care-team");
  await page.getByLabel("Condition", { exact: true }).selectOption("demo");
  await page.getByText("Find matches").click();
  await expect(page.getByText("Request coach")).toBeVisible();
  await verify(page, "matching");
  await page.getByText("Request coach").click();
  await page.getByText("Withdraw request").click();
  await expect(page.getByText(/withdrawn/)).toBeVisible();
  expect(posts).toBe(1);
});

test("CC01 accept, inspect, then clear stale chart on denial", async ({
  page,
}) => {
  await page.setViewportSize({ width: 680, height: 830 });
  await page.route("**/me", (r) =>
    r.fulfill({ json: { account: "staff", csrf: "demo" } }),
  );
  let status = "pending",
    revoked = false;
  await page.route("**/assignments?*", (r) => {
    const requested = new URL(r.request().url()).searchParams.get("status");
    return r.fulfill({
      json:
        status === requested
          ? [
              {
                request_id: "req",
                display_name: status === "accepted" ? "Alex Demo" : null,
                status,
                created_at: "2026-01-02T12:00:00Z",
              },
            ]
          : [],
    });
  });
  await page.route("**/care-requests/req/accept", (r) => {
    status = "accepted";
    return r.fulfill({ status: 204 });
  });
  await page.route("**/assignments/req/chart", (r) =>
    r.fulfill(
      revoked
        ? { status: 403 }
        : {
            json: {
              language: "English",
              label: "Activity",
              source: "Self-reported",
              effective: "2026-01-01",
            },
          },
    ),
  );
  await page.goto("/coach/queue");
  await expect(page.getByText("Accept request")).toBeVisible();
  await expect(page.getByText("View chart")).toHaveCount(0);
  await page.getByText("Accept request").click();
  await page.getByText("View chart").click();
  await expect(page.getByText(/Self-reported/)).toBeVisible();
  await verify(page, "roster");
  revoked = true;
  await page.getByText("View chart").click();
  await expect(page.getByText(/Access denied/)).toBeVisible();
  await expect(page.getByText(/Self-reported/)).toHaveCount(0);
  await expect(page.getByText("Alex Demo")).toHaveCount(0);
});
