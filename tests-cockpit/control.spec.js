import { test, expect } from "@playwright/test";

test.skip(Boolean(process.env.COCKPIT_TEST_BACKEND) && process.env.COCKPIT_TEST_BACKEND !== "mujoco", "Basic MuJoCo backend only");

test("screen-only controls, fresh frames, stop, export and responsive layout", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator("#external")).toHaveJSProperty("naturalWidth", 640);
  await expect(page.locator("#wrist")).toHaveJSProperty("naturalWidth", 640);
  await expect(page.locator('[data-direction="x_pos"]')).toBeDisabled();
  await page.locator("#claim").click();
  await expect(page.locator("#resume")).toBeEnabled();
  await page.locator("#resume").click();
  await expect(page.locator("#status")).toHaveText("就绪");
  const before = (await (await page.request.get("/api/state")).json()).state
    .tcp_m[0];
  await page.locator('[data-step="2"]').click();
  await page.locator('[data-direction="x_pos"]').click();
  await expect(page.locator("#last-command")).toContainText("完成");
  await expect
    .poll(
      async () =>
        (await (await page.request.get("/api/state")).json()).state.tcp_m[0],
    )
    .toBeGreaterThan(before + 0.001);
  await page.locator("#stop").click();
  await expect(page.locator("#status")).toHaveText("已停止");
  await expect(page.locator('[data-direction="x_pos"]')).toBeDisabled();
  const exported = await (await page.request.get("/api/export")).json();
  expect(exported.hardware).toBe(false);
  expect(
    exported.commands.some(
      (c) => c.action === "x_pos_2" && c.status === "completed",
    ),
  ).toBe(true);
  expect(exported.model_latency_ms).toBe(null);
  await page.locator("#task").selectOption("stack");
  await expect.poll(() => page.locator("#task").inputValue()).toBe("stack");
  page.once("dialog", (dialog) => dialog.accept());
  await page.locator("#reset").click();
  await expect(page.locator("#goal")).toContainText("叠在");
  await expect(page.locator("#status")).toHaveText("已停止");
  await page.locator("#release").click();
  await page.setViewportSize({ width: 375, height: 812 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await expect(page.locator("#stop")).toBeVisible();
});

test("a second browser cannot steal a live control lease", async ({
  page,
  context,
}) => {
  await page.goto("/");
  await page.locator("#claim").click();
  await expect(page.locator("#connection")).toContainText("持有控制权");
  const other = await context.newPage();
  await other.goto("/");
  await other.locator("#claim").click();
  await expect(other.locator("#toast")).toContainText("另一个页面");
  await expect(other.locator("#resume")).toBeDisabled();
  await other.close();
  await page.locator("#release").click();
});

test("late heartbeat errors cannot drop ownership after reset", async ({ page }) => {
  await page.goto("/");
  await page.locator("#claim").click();
  await expect(page.locator("#connection")).toContainText("持有控制权");
  let delayed;
  const captured = new Promise(resolve => { delayed = resolve; });
  let release;
  const gate = new Promise(resolve => { release = resolve; });
  let intercepted = false;
  await page.route("**/api/heartbeat", async route => {
    if (intercepted) return route.continue();
    intercepted = true;
    delayed();
    await gate;
    await route.fulfill({ status: 409, contentType: "application/json", body: JSON.stringify({ detail: "Old session" }) });
  });
  await captured;
  page.once("dialog", dialog => dialog.accept());
  await page.locator("#reset").click();
  await expect(page.locator("#claim")).toBeDisabled();
  release();
  await expect.poll(async () => (await (await page.request.get("/api/state")).json()).control_claimed).toBe(true);
  await expect(page.locator("#resume")).toBeEnabled();
  await page.locator("#release").click();
});

test("closing the owning page stops and releases without another command", async ({
  page,
  context,
}) => {
  await page.goto("/");
  await page.locator("#claim").click();
  await expect(page.locator("#resume")).toBeEnabled();
  await page.locator("#resume").click();
  await expect(page.locator("#status")).toHaveText("就绪");
  await page.close();
  const observer = await context.newPage();
  await observer.goto("/");
  await expect(observer.locator("#status")).toHaveText("已停止");
  await expect
    .poll(
      async () =>
        (await (await observer.request.get("/api/state")).json())
          .control_claimed,
    )
    .toBe(false);
});
