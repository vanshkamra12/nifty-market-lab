import { test, expect } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  page.on("response", (response) => {
    if (response.status() >= 400)
      errors.push(`${response.status()} ${response.url()}`);
  });
  await page.route("**/*", async (route) => {
    if (new URL(route.request().url()).origin !== "http://localhost:8765") {
      errors.push(`Unexpected external request: ${route.request().url()}`);
      await route.abort();
    } else {
      await route.continue();
    }
  });
  // The app's one-second timer advances only when the test advances it.
  await page.clock.install({ time: new Date("2026-01-01T00:00:00Z") });
  await page.clock.pauseAt(new Date("2026-01-01T00:00:10Z"));
  await page.goto("/");
  await expect(page.locator("#chain tr")).toHaveCount(5);
  page.__workspaceErrors = errors;
});

test.afterEach(async ({ page }) => {
  expect(page.__workspaceErrors, "page, console and resource errors").toEqual([]);
});

test("quote selector updates the ATM observation and suppresses invalid mids", async ({ page }) => {
  for (const [scenario, state] of [
    ["missing", "MISSING_SIDE"],
    ["crossed", "CROSSED"],
    ["stale", "STALE"],
    ["clock", "CLOCK_UNKNOWN"],
  ]) {
    await page.locator("#scenario").selectOption(scenario);
    await expect(page.locator("#observation-state")).toHaveText(state);
    await expect(page.locator("#chain tr.atm td:nth-child(3)")).toHaveText(state);
    await expect(page.locator("#observation-mid")).toHaveText("—");
    await expect(page.locator("#observation-reason")).not.toBeEmpty();
    await expect(page.locator("#quality-banner")).toHaveClass(/warning/);
  }
  await page.locator("#scenario").selectOption("healthy");
  await expect(page.locator("#observation-state")).toHaveText("OBSERVED");
  await expect(page.locator("#observation-mid")).toHaveText(/\d/);
});

test("stream events are repeatable and persist independently of quote health", async ({ page }) => {
  await page.locator("#inject-gap").click();
  await page.locator("#inject-gap").click();
  await expect(page.locator("#gap-count")).toHaveText("4");
  await expect(page.locator("#drop-count")).toHaveText("0");
  await page.locator("#inject-drop").click();
  await page.locator("#inject-drop").click();
  await expect(page.locator("#drop-count")).toHaveText("6");
  await expect(page.locator("#gap-count")).toHaveText("4");
  await page.locator("#scenario").selectOption("missing");
  await page.locator("#scenario").selectOption("healthy");
  await expect(page.locator("#observation-state")).toHaveText("OBSERVED");
  await expect(page.locator("#stream-state")).toHaveText("DEGRADED");
  await page.clock.runFor(3000);
  await expect(page.locator("#gap-count")).toHaveText("4");
  await expect(page.locator("#drop-count")).toHaveText("6");
  await expect(page.locator("#stream-state")).toHaveText("DEGRADED");
});

test("reconnect invalidates quotes until explicitly resumed and preserves the selected fault", async ({ page }) => {
  await page.locator("#scenario").selectOption("crossed");
  await page.locator("#reconnect").click();
  await expect(page.locator("#epoch-count")).toHaveText("2");
  await expect(page.locator("#stream-state")).toHaveText("WAITING");
  await expect(page.locator("#observation-mid")).toHaveText("—");
  for (const column of [1, 2, 5, 6]) {
    await expect(page.locator(`#chain tr td:nth-child(${column})`))
      .toHaveText(["—", "—", "—", "—", "—"]);
  }
  await expect(page.locator("#resume-epoch")).toBeVisible();
  await expect(page.locator("#resume-epoch")).toBeEnabled();
  await page.clock.runFor(5000);
  await expect(page.locator("#stream-state")).toHaveText("WAITING");
  await expect(page.locator("#observation-mid")).toHaveText("—");
  await page.locator("#resume-epoch").click();
  await expect(page.locator("#scenario")).toHaveValue("crossed");
  await expect(page.locator("#observation-state")).toHaveText("CROSSED");
  await expect(page.locator("#observation-mid")).toHaveText("—");
  await expect(page.locator("#stream-state")).toHaveText("OBSERVING");
  await page.locator("#scenario").selectOption("healthy");
  await expect(page.locator("#observation-mid")).toHaveText(/\d/);
});

test("pause freezes replay and reset reproduces the seeded path while clearing faults", async ({ page }) => {
  await page.clock.runFor(3000);
  const seededSpot = await page.locator("#spot").textContent();
  const seededChart = await page.locator("#chart-line").getAttribute("d");
  await page.locator("#pause").click();
  const pausedTime = await page.locator("#replay-time").textContent();
  await page.clock.runFor(3000);
  await expect(page.locator("#replay-time")).toHaveText(pausedTime);
  await expect(page.locator("#spot")).toHaveText(seededSpot);
  await page.locator("#pause").click();
  await page.clock.runFor(1000);
  await expect(page.locator("#replay-time")).not.toHaveText(pausedTime);
  await page.locator("#inject-gap").click();
  await page.locator("#inject-drop").click();
  await page.locator("#scenario").selectOption("stale");
  await page.locator("#reconnect").click();
  await page.locator("#reset").click();
  await expect(page.locator("#gap-count")).toHaveText("0");
  await expect(page.locator("#drop-count")).toHaveText("0");
  await expect(page.locator("#epoch-count")).toHaveText("1");
  await expect(page.locator("#scenario")).toHaveValue("healthy");
  await expect(page.locator("#replay-time")).toHaveText("SIM +00:00");
  await expect(page.locator("#spot")).toHaveText("25,000.00");
  await expect(page.locator("#stream-state")).toHaveText("OBSERVING");
  await page.clock.runFor(3000);
  await expect(page.locator("#spot")).toHaveText(seededSpot);
  await expect(page.locator("#chart-line")).toHaveAttribute("d", seededChart);
});

test("premium input changes both payoff paths and displayed bounds", async ({ page }) => {
  const beforeBull = await page.locator("#bull-path").getAttribute("d");
  const beforeBear = await page.locator("#bear-path").getAttribute("d");
  await page.locator("#premium").focus();
  await page.locator("#premium").press("End");
  await expect(page.locator("#premium-value")).toHaveText("190 points");
  await expect(page.locator("#breakeven")).toHaveText("26,190");
  await expect(page.locator("#payoff-range")).toHaveText("−190 to +10");
  await expect(page.locator("#bull-path")).not.toHaveAttribute("d", beforeBull);
  await expect(page.locator("#bear-path")).not.toHaveAttribute("d", beforeBear);
});

test("ML evaluation renders the versioned report for holdout and stress", async ({ page }) => {
  await expect(page.locator("#ml-lab")).toBeVisible();
  await expect(page.locator("#ml-table tr")).toHaveCount(5);
  await expect(page.locator("#ml-table tr td:first-child")).toHaveText([
    "Training prevalence", "Fixed age rule", "Logistic regression",
    "MLP · 32 / 16 units", "Shuffled-label control",
  ]);
  await expect(page.locator("#ml-split")).toHaveValue("test");
  await expect(page.locator("#ml-status")).toContainText(
    "380 eligible decisions in 16 independent synthetic sessions; positive prevalence 0.421.",
  );
  const mlp = page.locator("#ml-table tr").filter({ hasText: "MLP · 32 / 16 units" });
  await expect(mlp).toBeVisible();
  // These displayed values come from the committed canonical report.
  await expect(mlp.locator("td")).toHaveText([
    "MLP · 32 / 16 units", "0.450 [0.363, 0.561]", "0.287", "0.206", "5.625",
  ]);
  await page.locator("#ml-split").selectOption("stress");
  await expect(page.locator("#ml-table tr")).toHaveCount(5);
  await expect(page.locator("#ml-status")).toContainText(
    "238 eligible decisions in 16 independent synthetic sessions; positive prevalence 0.580.",
  );
  await expect(mlp.locator("td")).toHaveText([
    "MLP · 32 / 16 units", "0.652 [0.551, 0.782]", "0.283", "0.356", "2.250",
  ]);
  await expect(page.locator("#ml-status")).not.toContainText(/unavailable|loading/i);
});

for (const width of [320, 390]) {
  test(`mobile ${width}px keeps page content within the viewport`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await expect(page.locator("#observation-state")).toBeVisible();
    await expect(page.locator("#ml-table tr")).toHaveCount(5);   // the ML report is loaded before measuring
    await page.locator("#scenario").selectOption("missing");
    await page.locator("#reconnect").click();
    await page.locator("#resume-epoch").click();
    const dimensions = await page.evaluate(() => ({
      viewport: document.documentElement.clientWidth,
      document: document.documentElement.scrollWidth,
      body: document.body.scrollWidth,
    }));
    expect(dimensions.document).toBeLessThanOrEqual(dimensions.viewport + 1);
    expect(dimensions.body).toBeLessThanOrEqual(dimensions.viewport + 1);
  });
}
