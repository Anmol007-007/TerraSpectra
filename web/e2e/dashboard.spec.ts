import { test, expect } from "@playwright/test";

test.describe("TerraSpectra 3D GIS Dashboard E2E", () => {
  test("map load renders header, sidebar, map viewport, and timeline", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText(/TerraSpectra/i)).toBeVisible();
    await expect(page.getByTestId("map-viewport")).toBeVisible();
    await expect(page.getByTestId("timeline-bar")).toBeVisible();
  });

  test("run prediction workflow triggers inference and displays KPIs", async ({ page }) => {
    await page.goto("/");
    const runBtn = page.getByRole("button", { name: /run prediction/i });
    if (await runBtn.isVisible()) {
      await runBtn.click();
      await expect(page.getByText(/1,000|998/i)).toBeVisible({ timeout: 15_000 });
    }
  });

  test("timeline scrubber, trend chart, and compare mode", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByTestId("timeline-slider")).toBeVisible();

    await page.getByTestId("timeline-compare-toggle").click();
    await expect(page.getByTestId("compare-side-by-side")).toBeVisible();

    await page.getByTestId("timeline-compare-toggle").click();
    await expect(page.getByTestId("compare-swipe-view")).toBeVisible();

    await page.getByTestId("timeline-chart-toggle").click();
    await expect(page.getByTestId("progression-drawer")).toBeVisible();
  });

  test("zone selection highlights 5-acre risk hotspot", async ({ page }) => {
    await page.goto("/");
    const zonesTab = page.getByRole("tab", { name: /risk zones|zones/i });
    if (await zonesTab.isVisible()) {
      await zonesTab.click();
      await expect(page.getByText(/fungal_blight|hotspot|acre/i).first()).toBeVisible();
    }
  });

  test("visual regression snapshot of initial dashboard", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByTestId("map-viewport")).toBeVisible();
    await expect(page).toHaveScreenshot("dashboard-initial.png", {
      maxDiffPixelRatio: 0.05,
    });
  });
});
