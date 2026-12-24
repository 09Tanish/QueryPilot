import { test, expect } from "@playwright/test";
test("review, run, save and compare", async ({ page }) => {
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  page.on("pageerror", (e) => console.error(e));
  await page.goto("/");
  await expect(page.locator("tbody tr")).toHaveCount(10);
  if (process.env.QP_CAPTURE)
    await page.screenshot({ path: "/tmp/qp-desk.png" });
  await page.locator(".tools .primary").click();
  await expect(page.getByRole("dialog")).toContainText("LIMIT 10");
  await click("Approve run");
  await expect(
    page.getByText("Query successful", { exact: false }),
  ).toBeVisible();
  await click("Save");
  await page.getByRole("dialog").getByText("Save", { exact: true }).click();
  await click("Saved queries");
  await click("Open in editor");
  await click("Optimize query");
  await click("Compare queries");
  await click("Review comparison");
  await click("Approve all four statements");
  await expect(page.getByRole("dialog")).toContainText("match in this sample");
  await page.keyboard.press("Escape");
  await page.getByLabel("Ask Pilot AI").fill("monthly revenue");
  await page.getByTitle("Generate SQL").click();
  await click("Open in new tab");
  await expect(page.locator(".cm-content")).toContainText("strftime");
  await expect(page.locator("tbody tr")).toHaveCount(0);
});
test("mobile review and rejection", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.locator("tbody tr")).toHaveCount(10);
  if (process.env.QP_CAPTURE)
    await page.screenshot({ path: "/tmp/qp-mobile.png" });
  await page.getByTitle("New query").click();
  await page.locator(".cm-content").click();
  await page.keyboard.insertText("DELETE FROM orders");
  await page.keyboard.press("Control+Enter");
  await expect(page.locator(".errorBox")).toContainText("read-only");
});
test("dashboard identifies recurring statements without displaying their SQL", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator("tbody tr")).toHaveCount(10);
  await page.locator(".tools .primary").click();
  await page.getByText("Approve run").click();
  await expect(page.locator(".statusLine")).toContainText("Query successful");
  await page.getByRole("button", { name: "Dashboard" }).click();
  await expect(page.locator(".report")).toContainText(
    "Most frequent statement ID",
  );
  await expect(page.locator(".report")).not.toContainText("completed");
  await expect(page.locator(".report .record pre").first()).toHaveText(
    /^[a-f0-9]{20}$/,
  );
});
