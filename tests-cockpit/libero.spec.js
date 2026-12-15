import { test, expect } from "@playwright/test";

test.skip(process.env.COCKPIT_TEST_BACKEND !== "libero", "Requires a running optional LIBERO cockpit");

const readState = async (page) => (await page.request.get("/api/state")).json();
async function claim(page) {
  await page.goto("/");
  await expect(page.locator("#external")).toHaveJSProperty("naturalWidth", 640);
  await expect(page.locator("#wrist")).toHaveJSProperty("naturalWidth", 640);
  await page.locator("#claim").click();
  await expect(page.locator("#resume")).toBeEnabled();
}
async function action(page, selector, name) {
  await page.locator(selector).click();
  await expect.poll(async () => (await readState(page)).last_command, { timeout: 15000 })
    .toMatchObject({ action: name, status: "completed" });
  await expect(page.locator(selector)).toBeEnabled();
}

test("LIBERO rendered translation, rotation, gripper, stop and export", async ({ page }) => {
  await claim(page);
  await page.locator("#resume").click();
  await expect(page.locator("#rotation-controls")).toBeVisible();
  const before = (await readState(page)).state;
  await page.locator('[data-step="10"]').click();
  await action(page, '[data-direction="z_pos"]', "z_pos_10");
  expect((await readState(page)).state.tcp_m[2]).toBeGreaterThan(before.tcp_m[2] + .003);
  await action(page, '[data-action="rz_pos_5"]', "rz_pos_5");
  await action(page, '[data-action="rz_neg_5"]', "rz_neg_5");
  await action(page, '[data-action="open"]', "open");
  const openWidth = (await readState(page)).state.gripper_width_mm;
  await action(page, '[data-action="close"]', "close");
  expect((await readState(page)).state.gripper_width_mm).toBeLessThan(openWidth - 5);
  await action(page, '[data-action="open"]', "open");

  const oldGeneration = (await readState(page)).generation;
  await page.locator('[data-step="40"]').click();
  await page.locator('[data-direction="z_pos"]').click();
  await page.locator("#stop").click();
  await expect(page.locator("#status")).toHaveText("已停止");
  const stopped = await readState(page);
  expect(stopped.generation).toBeGreaterThan(oldGeneration);
  expect(stopped.last_command.status).toBe("cancelled");
  await expect(page.locator('[data-direction="z_pos"]')).toBeDisabled();
  const exported = await (await page.request.get("/api/export")).json();
  expect(exported).toMatchObject({ backend: "libero", hardware: false, model_calls_observable: false, model_latency_ms: null });
  expect(exported.commands.filter(c => c.status === "completed").length).toBe(6);
  await page.locator("#release").click();
});

test("all seven official scenes reset into fresh paired images", async ({ page }) => {
  test.setTimeout(180000);
  await claim(page);
  const tasks = Object.keys((await readState(page)).capabilities.tasks);
  expect(tasks).toHaveLength(7);
  let previous = (await readState(page)).session_id;
  for (const task of tasks) {
    await page.locator("#task").selectOption(task);
    page.once("dialog", dialog => dialog.accept());
    await page.locator("#reset").click();
    await expect.poll(async () => (await readState(page)).task, { timeout: 25000 }).toBe(task);
    await expect(page.locator("#resume")).toBeEnabled({ timeout: 25000 });
    const state = await readState(page);
    expect(state.session_id).not.toBe(previous);
    previous = state.session_id;
    expect(state.status).toBe("stopped");
    expect(state.camera.error).toBeNull();
    expect(state.camera.age_ms).toBeLessThan(1500);
    expect(state.capabilities.official_task).not.toBe("");
    await expect(page.locator("#goal")).toHaveText(state.capabilities.tasks[task].goal);
    await expect(page.locator("#external")).toHaveJSProperty("naturalWidth", 640);
    await expect(page.locator("#wrist")).toHaveJSProperty("naturalWidth", 640);
    await page.screenshot({ path: test.info().outputPath(`${task}.png`), fullPage: true });
  }
  await page.locator("#release").click();
});
