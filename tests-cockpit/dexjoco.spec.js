import { test, expect } from "@playwright/test";

test.skip(process.env.COCKPIT_TEST_BACKEND !== "dexjoco", "Requires isolated DexJoCo cockpit");
const state = async page => (await page.request.get("/api/state")).json();

async function connect(page) {
  await page.goto("/");
  for (const id of ["external", "wrist_left", "wrist_right"]) {
    await expect(page.locator(`#${id}`)).toHaveJSProperty("naturalWidth", 640);
  }
  await page.locator("#claim").click();
  await expect(page.locator("#resume")).toBeEnabled();
}
async function move(page, selector, action) {
  await page.locator(selector).click();
  await expect.poll(async () => (await state(page)).last_command).toMatchObject({action, status: "completed"});
  await expect(page.locator(selector)).toBeEnabled();
}

test("three cameras, independent hands, finger targets, stop and export", async ({page}) => {
  test.setTimeout(60000);
  await connect(page);
  await expect(page.locator("#parallel-gripper")).toBeHidden();
  await page.locator("#resume").click();
  await page.locator('[data-step="10"]').click();
  const before = (await state(page)).state.arms;
  await move(page, '[data-direction="z_pos"]', "right_z_pos_10");
  const after = (await state(page)).state.arms;
  expect(after.right.tcp_m[2]).toBeGreaterThan(before.right.tcp_m[2] + .003);
  expect(Math.abs(after.left.tcp_m[2] - before.left.tcp_m[2])).toBeLessThan(.004);
  await page.locator('[data-arm="left"]').click();
  await expect(page.locator("#hand-side")).toHaveText("左手");
  await move(page, '[data-direction="z_pos"]', "left_z_pos_10");
  await move(page, '[data-action="rz_pos_5"]', "left_rz_pos_5");
  await move(page, '[data-action="rz_neg_5"]', "left_rz_neg_5");
  const fingersBefore = (await state(page)).state.arms;
  await move(page, '[data-action="index_pos"]', "left_index_pos");
  const fingersAfter = (await state(page)).state.arms;
  expect(fingersAfter.left.hand_targets_deg[1]).toBeGreaterThan(fingersBefore.left.hand_targets_deg[1] + 4);
  expect(fingersAfter.right.hand_targets_deg).toEqual(fingersBefore.right.hand_targets_deg);
  await page.locator(".joint-details summary").click();
  await move(page, '[data-action="joint_12_pos"]', "left_joint_12_pos");
  await expect(page.locator("#hand-joint-12")).not.toHaveText("—");
  await page.locator(".joint-details summary").click();
  await move(page, '[data-action="hand_close"]', "left_hand_close");
  await page.keyboard.press("f");
  await expect.poll(async () => (await state(page)).last_command).toMatchObject({action: "left_hand_open", status: "completed"});
  await expect(page.locator('[data-action="hand_close"]')).toBeEnabled();
  await page.locator('[data-action="hand_close"]').click();
  await expect(page.locator('[data-arm="right"]')).toBeDisabled();
  await page.locator("#stop").click();
  await expect(page.locator("#status")).toHaveText("已停止");
  const stopped = await state(page);
  expect(stopped.last_command.status).toBe("cancelled");
  expect(stopped.state.arms.left.hand_command).toBe("hold");
  expect(stopped.state.arms.right.hand_command).toBe("hold");
  const exported = await (await page.request.get("/api/export")).json();
  expect(exported).toMatchObject({backend: "dexjoco", hardware: false, model_calls_observable: false});
  expect(exported.state.capabilities.benchmark_horizon_enforced).toBe(false);
  expect(exported.commands.every(c => /^(left|right)_/.test(c.action))).toBe(true);
  expect(JSON.stringify(exported.state.state)).not.toContain("food_pose");
  await page.locator("#release").click();
});

test("switching official scenes clears old frames and keeps controls stopped", async ({page}) => {
  test.setTimeout(60000);
  await connect(page);
  const first = (await state(page)).session_id;
  for (const task of ["hanoi", "microwave"]) {
    await page.locator("#task").selectOption(task);
    page.once("dialog", d => d.accept());
    await page.locator("#reset").click();
    await expect.poll(async () => (await state(page)).task).toBe(task);
    await expect(page.locator("#resume")).toBeEnabled();
    await expect(page.locator("#status")).toHaveText("已停止");
    for (const id of ["external", "wrist_left", "wrist_right"]) {
      await expect(page.locator(`#${id}`)).toHaveJSProperty("naturalWidth", 640);
    }
    expect((await state(page)).camera.error).toBeNull();
    await page.screenshot({path: test.info().outputPath(`${task}.png`), fullPage: true});
  }
  expect((await state(page)).session_id).not.toBe(first);
  await page.locator("#release").click();
});

test("lease exclusion and lost state disable dexterous controls", async ({page, context}) => {
  await connect(page);
  const other = await context.newPage();
  await other.goto("/");
  await other.locator("#claim").click();
  await expect(other.locator("#toast")).toContainText("另一个页面");
  await other.close();
  await page.locator("#resume").click();
  await expect(page.locator('[data-action="index_pos"]')).toBeEnabled();
  await context.setOffline(true);
  await expect(page.locator('[data-action="index_pos"]')).toBeDisabled();
  await expect(page.locator('[data-action="hand_close"]')).toBeDisabled();
  await context.setOffline(false);
  await expect.poll(async () => (await state(page)).status).toBe("stopped");
  await expect.poll(async () => (await state(page)).control_claimed).toBe(false);
});

test("a disappearing controller stops both hands and releases the lease", async ({page, context}) => {
  await connect(page);
  await page.locator("#resume").click();
  await expect(page.locator("#status")).toHaveText("就绪");
  await page.close();
  const observer = await context.newPage();
  await observer.goto("/");
  await expect.poll(async () => (await state(observer)).control_claimed).toBe(false);
  const result = await state(observer);
  expect(result.status).toBe("stopped");
  expect(result.state.arms.left.hand_command).toBe("hold");
  expect(result.state.arms.right.hand_command).toBe("hold");
});
