import { test, expect } from "@playwright/test";

for (const [name, width, height] of [["desktop", 1440, 1080], ["laptop", 1024, 768], ["tablet", 768, 1024], ["mobile", 375, 812]]) {
  test(`${name}: paired images, responsive layout and always-visible stop`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/");
    await expect(page.locator("#external")).toHaveJSProperty("naturalWidth", 640);
    for (const camera of process.env.COCKPIT_TEST_BACKEND === "dexjoco" ? ["wrist_left", "wrist_right"] : ["wrist"]) {
      await expect(page.locator(`#${camera}`)).toHaveJSProperty("naturalWidth", 640);
    }
    await expect(page.locator("#camera-message")).toBeHidden();
    await expect(page.locator('a[href="/api/export"]:visible')).toHaveCount(1);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    expect(await page.locator("body").evaluate(el => getComputedStyle(el).fontFamily)).toContain("Helvetica Neue");
    await page.screenshot({ path: test.info().outputPath(`${name}.png`), fullPage: true });
    await page.locator(".grip-buttons:visible").scrollIntoViewIfNeeded();
    const stop = await page.locator("#stop").boundingBox();
    expect(stop.y).toBeGreaterThanOrEqual(0);
    expect(stop.y + stop.height).toBeLessThanOrEqual(height);
    await expect(page.locator("#stop")).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.locator(".guide summary").click();
    await expect(page.locator("#prompt")).toBeVisible();
    await expect(page.locator("#prompt")).toHaveValue(/不要读取隐藏物体坐标/);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  });
}

test("Skydive instructions are copied and the guide opens from navigation", async ({ page, context }) => {
  await page.goto("/");
  await expect(page.locator("#goal")).not.toContainText("正在准备");
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.locator("#instructions").click();
  await expect(page.locator("#toast")).toContainText("操控说明已复制");
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain("不要读取隐藏物体坐标");
  await page.locator('nav a[href="#guide"]').click();
  await expect(page.locator("#prompt")).toBeVisible();
});
