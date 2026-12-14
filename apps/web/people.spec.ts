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

test("PT05 records, plots and corrects a reading without filling missing days", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const timestamp = (days: number) =>
    new Date(Date.now() - days * 86400000).toISOString();
  let rows = [1, 3, 5, 15].map((day, i) => ({
    metric: "weight",
    unit: "kg",
    value: 68 + i,
    observed_at: timestamp(day),
    source: "manual",
    reading_id: String(i),
  }));
  await page.route("**/care-requests", (r) =>
    r.fulfill({
      json: [
        {
          status: "accepted",
          request_id: "assignment",
          display_name: "Jordan Reed",
          skill: "Activity",
        },
      ],
    }),
  );
  await page.route("**/patients/me/timeline?*", (r) =>
    r.fulfill({ json: rows }),
  );
  let saves = 0;
  await page.route("**/patients/me/observations", (r) => {
    const payload = r.request().postDataJSON();
    const id = r.request().headers()["idempotency-key"];
    expect(id).toBeTruthy();
    expect(payload.assignment).toBe("assignment");
    rows = [
      { ...payload, reading_id: id },
      ...rows.filter((x) => x.reading_id !== payload.replaces),
    ];
    saves++;
    return r.fulfill({ status: 201, json: id });
  });
  await page.goto("/health/readings");
  await expect(page.locator("svg circle")).toHaveCount(3);
  await verify(page, "readings");
  await page.getByText("30 days").click();
  await expect(page.locator("svg circle")).toHaveCount(4);
  await page.getByLabel("Share with").selectOption("assignment");
  await page.getByRole("spinbutton").fill("66.2");
  await page.getByText("Save reading").click();
  await expect(page.getByText("66.2 kg", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Correct reading" }).first().click();
  await page.getByRole("spinbutton").fill("65.9");
  await page.getByText("Save correction").click();
  await expect(page.getByText("65.9 kg (corrected)")).toBeVisible();
  await expect(page.locator("svg circle")).toHaveCount(5);
  expect(saves).toBe(2);
  await page.getByLabel("Metric").selectOption("pulse");
  await expect(page.getByText("No measurements in this period.")).toBeVisible();
});

test("CC02 overdue review needs separate acknowledgement and resolution", async ({
  page,
}) => {
  await page.setViewportSize({ width: 600, height: 760 });
  await page.route("**/me", (r) =>
    r.fulfill({ json: { account: "staff", csrf: "demo" } }),
  );
  let ack = false,
    done = false;
  await page.route("**/api/v1/clinics/*/alerts", (r) =>
    r.fulfill({
      json: [
        {
          event_id: "one",
          display_name: "Alex Demo",
          metric: "weight",
          unit: "kg",
          value: 68,
          observed_at: "2026-12-01T10:00:00Z",
          source: "manual",
          due_at: "2026-12-02T10:00:00Z",
          overdue: !ack,
          acknowledged_at: ack ? "saved" : null,
          resolved_at: done ? "saved" : null,
          outcome: done ? "Reviewed" : null,
        },
      ],
    }),
  );
  await page.route("**/alerts/one/acknowledge", (r) => {
    ack = true;
    return r.fulfill({ status: 204 });
  });
  await page.route("**/alerts/one/resolve", (r) => {
    done = true;
    return r.fulfill({ status: 204 });
  });
  await page.goto("/coach/alerts");
  await expect(page.getByText("Acknowledgement overdue")).toBeVisible();
  await verify(page, "reviews");
  await page.getByRole("button", { name: "Acknowledge" }).click();
  await expect(page.getByText(/Awaiting resolution/)).toBeVisible();
  expect(done).toBe(false);
  await page.getByText("Resolve: Reviewed").click();
  await expect(page.getByText("Resolved: Reviewed")).toBeVisible();
});

test("PT06 repeated DST hour, failed move retains original and focuses alternatives", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 850 });
  const first = {
    slot_id: "first",
    display_name: "Jordan Reed",
    starts: "2027-11-07T05:00:00Z",
    ends: "2027-11-07T05:30:00Z",
  };
  const second = {
    ...first,
    slot_id: "second",
    starts: "2027-11-07T06:00:00Z",
    ends: "2027-11-07T06:30:00Z",
  };
  const next = {
    ...first,
    slot_id: "next",
    starts: "2027-11-08T15:00:00Z",
    ends: "2027-11-08T15:30:00Z",
  };
  let taken = false,
    cancelled = false,
    moved = false;
  await page.route("**/availability", (r) =>
    r.fulfill({ json: taken ? [next] : [second, next] }),
  );
  await page.route("**/appointments", (r) =>
    r.fulfill({
      json: cancelled
        ? []
        : [
            {
              ...(moved ? next : first),
              purpose: "Care planning",
              notify: true,
              visit_id: "v1",
              version: moved ? 2 : 1,
            },
          ],
    }),
  );
  await page.route("**/appointments/v1/reschedule", (r) => {
    const data = r.request().postDataJSON();
    expect(data.version).toBe(1);
    if (data.slot_id === "second") {
      taken = true;
      return r.fulfill({ status: 409 });
    }
    moved = true;
    return r.fulfill({ json: { visit_id: "v1", version: 2 } });
  });
  await page.route("**/appointments/v1/cancel", (r) => {
    expect(r.request().postDataJSON().version).toBe(2);
    cancelled = true;
    return r.fulfill({ json: { visit_id: "v1", version: 3 } });
  });
  await page.goto("/visits");
  await page.getByLabel("Time zone").selectOption("America/New_York");
  await expect(page.getByText(/1:00 AM EDT/)).toBeVisible();
  await page.getByText("Reschedule").click();
  await page.getByRole("button", { name: /1:00 AM EST/ }).click();
  await page.getByText("Confirm new time").click();
  await expect(
    page.getByText(
      "This time was just booked. Your original visit is still confirmed.",
    ),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Alternative times" }),
  ).toBeFocused();
  await expect(page.getByText(/1:00 AM EDT/)).toBeVisible();
  await verify(page, "visit-conflict");
  await page.getByRole("button", { name: /10:00 AM EST/ }).click();
  await page.getByText("Confirm new time").click();
  await expect(page.getByText("Visit rescheduled.")).toBeVisible();
  page.once("dialog", async (dialog) => {
    expect(dialog.message()).toContain("Jordan Reed");
    expect(dialog.message()).toContain("Nov 8");
    await dialog.accept();
  });
  await page.getByText("Cancel visit").click();
  await expect(page.getByText("Visit cancelled.")).toBeVisible();
  await expect(page.getByText("No visits scheduled.")).toBeVisible();
});

test("PT06 retries preserve the idempotency key and selected purpose", async ({
  page,
}) => {
  await page.setViewportSize({ width: 640, height: 920 });
  const slot = {
    display_name: "Sam Lee",
    slot_id: "demo",
    starts: "2027-07-06T12:00:00Z",
    ends: "2027-07-06T12:30:00Z",
  };
  let key = "",
    saved = false;
  await page.route("**/availability", (r) =>
    r.fulfill({ json: saved ? [] : [slot] }),
  );
  await page.route("**/appointments", (r) => {
    if (r.request().method() === "GET")
      return r.fulfill({
        json: saved
          ? [
              {
                ...slot,
                visit_id: "example",
                version: 1,
                purpose: "Care planning",
                notify: true,
              },
            ]
          : [],
      });
    const incoming = r.request().headers()["idempotency-key"];
    expect(incoming).toBeTruthy();
    expect(r.request().postDataJSON()).toEqual({
      slot_id: "demo",
      purpose: "Care planning",
      notify: true,
    });
    if (!key) {
      key = incoming;
      return r.fulfill({ status: 503 });
    }
    expect(incoming).toBe(key);
    saved = true;
    return r.fulfill({
      status: 201,
      json: { visit_id: "example", version: 1 },
    });
  });
  await page.goto("/visits");
  await page.getByLabel("Time zone").selectOption("Asia/Kolkata");
  await page.getByLabel("Visit purpose").selectOption("Care planning");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: /Sam Lee/ }).click();
  await verify(page, "visits");
  await page.getByText("Confirm booking").click();
  await expect(page.getByText(/Unable to confirm/)).toBeVisible();
  await page.getByText("Confirm booking").click();
  await expect(page.getByText("Visit confirmed.")).toBeVisible();
});

test("PT08 retries with the same key and clears revoked messages", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("**/threads/*/seen/*", (r) => r.fulfill({ status: 204 }));
  await page.route("**/inbox/events", (r) =>
    r.fulfill({
      contentType: "text/event-stream",
      body: "retry: 60000\ndata: refresh\n\n",
    }),
  );
  await page.route("**/clinics/*/inbox", (r) =>
    r.fulfill({
      json: [
        {
          request_id: "12345678",
          display_name: "Sam Demo",
          skill: "Activity coaching",
        },
      ],
    }),
  );
  const keys: string[] = [];
  let revoked = false;
  await page.route("**/threads/*/messages*", async (r) => {
    if (revoked && r.request().method() === "POST")
      return r.fulfill({ status: 403 });
    if (r.request().method() === "POST") {
      keys.push(r.request().headers()["idempotency-key"]);
      return keys.length === 1 ? r.abort() : r.fulfill({ json: 2 });
    }
    return r.fulfill({
      json: r.request().url().endsWith("after=0")
        ? [
            {
              mine: false,
              position: 1,
              body: "How did your walk go?",
              sent_at: "2026-01-01T10:00:00Z",
            },
          ]
        : [],
    });
  });
  await page.goto("/inbox");
  await expect(page.getByText("How did your walk go?")).toBeVisible();
  const input = page.getByRole("textbox", { name: "Message" });
  await input.fill("I walked around the park this morning.");
  await verify(page, "inbox");
  await input.press("Tab");
  await page.keyboard.press("Enter");
  await expect(page.getByText("Failed", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Retry" }).press("Enter");
  await expect(page.getByText("Sent", { exact: true })).toBeVisible();
  expect(keys[0]).toBeTruthy();
  expect(keys[1]).toBe(keys[0]);
  revoked = true;
  await input.fill("Another note");
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByText(/Conversation unavailable/)).toBeVisible();
  await expect(page.getByRole("log")).toHaveCount(0);
});

const planItem = {
  plan_id: "example",
  goal: "Keep a daily activity journal",
  medication: "Sample A",
  due_at: "2026-01-01T10:00:00Z",
  approved_at: "2025-12-30T10:00:00Z",
  status: "unreported",
};
test("PT07 report once and mute Today without changing schedule", async ({
  page,
}) => {
  let muted = false,
    count = 0;
  await page.route("**/me/plan", (r) =>
    r.fulfill({
      json: {
        muted,
        items: [{ ...planItem, status: count ? "skipped" : "unreported" }],
      },
    }),
  );
  await page.route("**/me/preferences", (r) => {
    muted = r.request().postDataJSON().muted;
    return r.fulfill({ status: 204 });
  });
  await page.route("**/adherence-events", (r) => {
    expect(r.request().postDataJSON().result).toBe("skipped");
    count++;
    return r.fulfill({ status: 204 });
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/health/plan");
  await page.getByText(/unreported$/).waitFor();
  await verify(page, "care-plan");
  await page.getByRole("button", { name: /Mute Today/ }).press("Enter");
  await expect(page.getByText(/Resume Today/)).toBeVisible();
  await page.getByText("Mark skipped").click();
  await expect(page.getByText(/status: skipped/)).toBeVisible();
  expect(count).toBe(1);
});
test("PT02 Today allows independent retry of reminder data", async ({
  page,
}) => {
  let retry = false;
  await page.route("**/me/plan", (r) =>
    retry
      ? r.fulfill({ json: { items: [planItem], muted: false } })
      : r.fulfill({ status: 503 }),
  );
  await page.route("**/me/today", (r) =>
    r.fulfill({
      json: {
        unread: 2,
        visit: null,
        latest: null,
        tasks: [{ note: "Discuss the journal", due_at: planItem.due_at }],
      },
    }),
  );
  await page.goto("/today");
  await expect(page.getByText(/2 unread/)).toBeVisible();
  retry = true;
  await page.getByText("Reload").click();
  await expect(page.getByText(/awaiting a report/)).toBeVisible();
  await verify(page, "today-care");
});
test("DR01 stale decision requires a fresh review", async ({ page }) => {
  await page.route("**/reviews", (r) =>
    r.fulfill({
      json: [
        {
          ...planItem,
          patient_label: "Demo patient",
          version: 2,
          may_sign: true,
          allergies: null,
          source: "Activity journal",
        },
      ],
    }),
  );
  await page.route("**/care-plans/*/approve", (r) =>
    r.fulfill({ status: 409 }),
  );
  await page.goto("/provider/review");
  await expect(page.getByText("Allergies: Unknown")).toBeVisible();
  const approve = page.getByText("Approve version 2");
  await expect(approve).toBeDisabled();
  await page
    .getByLabel(/Review rationale/)
    .fill("Reviewed the synthetic journal.");
  await verify(page, "provider-review");
  await approve.click();
  await expect(page.getByText(/record changed/)).toBeVisible();
  await expect(approve).toHaveCount(0);
});
test("CC02 coach can follow up without editing a medication", async ({
  page,
}) => {
  await page.route("**/clinics/*/coach/plans", (r) =>
    r.fulfill({
      json: [
        {
          assignment: "demo",
          display_name: "Demo patient",
          items: [planItem],
          tasks: [],
        },
      ],
    }),
  );
  await page.goto("/coach/plans");
  await expect(page.getByText(/Sample A/)).toBeVisible();
  await expect(page.getByText("Mark taken")).toHaveCount(0);
  await page.getByLabel(/Follow-up note/).fill("Review journal");
  await page.getByLabel(/Due in local time/).fill("2030-01-01T10:00");
  await expect(page.getByText("Create follow-up")).toBeEnabled();
  await verify(page, "coach-plans");
});

test("PT10 review, keyboard confirmation and retry", async ({ page }) => {
  await page.route("**/surveys/v1", (r) =>
    r.fulfill({ json: { survey_open: true, version: 1 } }),
  );
  const keys: string[] = [];
  await page.route("**/surveys/v1/responses", (r) => {
    keys.push(r.request().headers()["idempotency-key"]);
    return keys.length === 1
      ? r.abort()
      : r.fulfill({ json: "demo-confirmation" });
  });
  await page.goto("/surveys");
  const select = page.getByRole("combobox");
  await select.waitFor();
  await page.getByText("Review answer").first().click();
  await expect(select).toBeFocused();
  await select.selectOption({ label: "Easy" });
  await page.getByText("Review answer").first().press("Enter");
  await verify(page, "survey");
  await page.getByText("Confirm submission").press("Enter");
  await expect(page.getByText(/Submission unconfirmed/)).toBeVisible();
  await page.getByText("Confirm submission").click();
  await expect(page.getByText(/demo-confirmation/)).toBeVisible();
  expect(keys[1]).toBe(keys[0]);
});
test("PT09 explains resource matching", async ({ page }) => {
  await page.route("**/feed", (r) =>
    r.fulfill({
      json: {
        personalized: true,
        items: [
          {
            title: "Activity journal",
            content:
              "Use the journal to prepare questions for your next visit.",
            source: "Demo clinic",
            reviewed: "2026-01-01",
            language: "English",
            why: "Condition match",
          },
        ],
      },
    }),
  );
  await page.setViewportSize({ width: 320, height: 700 });
  await page.goto("/learn");
  await page.getByText(/Why shown/).waitFor();
  await verify(page, "learn");
});
test("AD02 suppressed snapshot and audit", async ({ page }) => {
  await page.route("**/admin/metrics*", (r) =>
    r.fulfill({
      json: {
        as_of: "2026-01-01",
        cohort: null,
        settings: { version: 0, survey_open: true },
        recent: [
          {
            action: "operations.metrics",
            allowed: true,
            occurred_at: "2026-01-01",
          },
        ],
        reports: [],
      },
    }),
  );
  await page.goto("/admin/overview");
  await page.getByText(/Suppressed/).waitFor();
  await verify(page, "operations");
});
test("AD03 requires evidence to take a case", async ({ page }) => {
  await page.route("**/privacy/requests", (r) =>
    r.fulfill({
      json: [
        {
          receipt: "demo-case",
          answer: "Request a copy of demo records",
          due: "2025-01-01",
          version: 0,
          state: "open",
          mine: false,
          history: [],
        },
      ],
    }),
  );
  await page.goto("/admin/privacy");
  await expect(page.getByText("Assign to me")).toBeDisabled();
  await page.getByLabel("Review evidence").fill("Checked request");
  await expect(page.getByText("Assign to me")).toBeEnabled();
  await verify(page, "privacy");
});
test("DR02 order stays in draft", async ({ page }) => {
  await page.route("**/clinics/*/encounters", (r) =>
    r.fulfill({
      json: [
        {
          plan_id: "demo-plan",
          patient_label: "Demo patient",
          version: 0,
          plan_version: 2,
        },
      ],
    }),
  );
  await page.goto("/provider/encounters");
  await page.getByText(/Draft only/).waitFor();
  await expect(page.getByText("Save encounter")).toBeDisabled();
  await verify(page, "encounter");
});

const trial = {
  site_id: "demo",
  title: "Activity journal pilot",
  site: "Demo clinic",
  registry: "DEMO",
  contact: "Demo study desk",
  protocol: 1,
  sponsor: "Example research team",
  phase: "Pilot",
  conditions: "Activity",
  status: "RECRUITING",
  synced: "2026-12-12T10:00:00Z",
  source_date: "2026-12-10",
  eligibility: "Uses a demo activity journal.",
  available: true,
  actions: [],
  events: [],
  criterion: "unknown",
  reason: "Current authorization required",
};
test("PT11 interest stays separate from enrollment and withdrawal requires confirmation", async ({
  page,
}) => {
  let interested = false;
  await page.route("**/studies", (r) =>
    r.fulfill({
      json: [
        interested
          ? {
              ...trial,
              stage: "interest",
              enrollment_id: "demo",
              actions: ["withdraw", "authorize", "consent"],
            }
          : trial,
        {
          ...trial,
          site_id: "closed",
          available: false,
          title: "Archived pilot",
        },
      ],
    }),
  );
  await page.route("**/studies/demo/interest", (r) => {
    interested = true;
    return r.fulfill({ json: "demo" });
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/trials");
  await expect(page.getByText("Express interest").last()).toBeDisabled();
  await page.getByText("Express interest").first().press("Enter");
  await page.getByText(/Interest received/).waitFor();
  await verify(page, "trials");
  await page.getByText("Withdraw from study").click();
  await expect(page.getByText("Confirm withdraw")).toBeVisible();
});
test("TR01 unknown evidence blocks enrollment", async ({ page }) => {
  await page.route("**/study-visits", (r) =>
    r.fulfill({
      json: [
        {
          ...trial,
          stage: "interest",
          enrollment_id: "demo",
          actions: ["screen"],
          reason: "Eligibility requires evidence",
        },
      ],
    }),
  );
  await page.goto("/research/visits");
  await page.getByText("Record eligibility evidence").click();
  await expect(page.getByText("Approve enrollment")).toHaveCount(0);
  await expect(page.getByText("Confirm screen")).toBeDisabled();
  await verify(page, "study-visits");
});
test("TR02 report only exposes aggregate values", async ({ page }) => {
  await page.route("**/research/totals", (r) =>
    r.fulfill({ json: [{ site_id: "Example", total: null }] }),
  );
  await page.goto("/research/reports");
  await page.getByText(/Suppressed/).waitFor();
  await expect(page.getByText("Download aggregate CSV")).toBeVisible();
  await verify(page, "study-reports");
});

const reviewPlan = "00000000-0000-4000-8000-000000000005";
const reviewPath = "/provider/review/" + reviewPlan + "/draft";
const point = {
  metric: "pulse",
  unit: "bpm",
  reading_id: "sample-02",
  value: 81,
  observed_at: "2026-12-13T09:00:00Z",
};
const evidence = {
  plan_id: reviewPlan,
  plan_version: 2,
  patient_label: "Demo patient",
  goal: "Keep an activity journal",
  due: "2026-12-12T09:00:00Z",
  adherence: "unreported",
  message: "Meri appointment kab hai?",
  days: 7,
  start: "2026-12-08T00:00:00Z",
  trends: [
    {
      metric: "pulse",
      unit: "bpm",
      count: 2,
      days_without_data: 5,
      first: {
        ...point,
        reading_id: "sample-01",
        value: 78,
        observed_at: "2026-12-11T09:00:00Z",
      },
      latest: point,
      change: 3,
    },
  ],
};
test("AI01 shows cited facts and closes stale evidence", async ({ page }) => {
  await page.route("**/review-queue/*?days=*", (r) =>
    r.fulfill({ json: evidence }),
  );
  await page.route("**/summaries", (r) =>
    r.fulfill({
      json: {
        draft_id: "demo",
        model: "extractive-en-hi-v1",
        evidence,
        category: "Scheduling",
        translation: "When is my appointment?",
        reply: "Could you confirm which visit you are asking about?",
      },
    }),
  );
  await page.route("**/summaries/demo/decision", (r) =>
    r.fulfill({ status: 409 }),
  );
  await page.goto(reviewPath);
  await page.getByText("Generate cited draft").press("Enter");
  await expect(page.getByText(/sample-01/)).toBeVisible();
  await expect(page.getByText(/When is my appointment/)).toBeVisible();
  await verify(page, "assisted-review");
  await page.getByLabel("Reviewer note or edited reply").fill("Checked source");
  await page.getByText("Approve draft").click();
  await expect(page.getByText(/record changed/)).toBeVisible();
  await expect(page.getByText(/sample-01/)).toHaveCount(0);
});
test("AI01 disabled generation preserves manual trends", async ({ page }) => {
  await page.route("**/review-queue/*?days=*", (r) =>
    r.fulfill({ json: evidence }),
  );
  await page.route("**/summaries", (r) => r.fulfill({ status: 503 }));
  await page.goto(reviewPath);
  await page.getByText("Generate cited draft").click();
  await page.getByText(/Drafting unavailable/).waitFor();
  await expect(page.getByText(/5 of 7/)).toBeVisible();
  await expect(page.getByText("Approve draft")).toHaveCount(0);
});
test("AI01 patient sharing requires explicit input", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("**/review-shares", (r) =>
    r.fulfill({
      json: [
        {
          plan_id: reviewPlan,
          goal: "Activity journal",
          display_name: "Demo provider",
          expires: null,
        },
      ],
    }),
  );
  await page.goto("/health/share");
  await expect(page.getByText("Share for 24 hours")).toBeDisabled();
  await page.getByLabel("Message for review").fill(evidence.message);
  await verify(page, "review-share");
});
