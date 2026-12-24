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

test("connection capabilities, relationship search and private model preview", async ({
  page,
}) => {
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await page.goto("/");
  await expect(page.locator("tbody tr")).toHaveCount(10);
  await click("Commerce DB");
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("EXPLAIN QUERY PLAN");
  await click("Test connection");
  await expect(dialog).toContainText("7 tables visible");
  await page.keyboard.press("Escape");
  await page.getByTitle("View relationships").click();
  await page.getByLabel("Filter relationships").fill("customer_id");
  await expect(dialog.getByRole("button", { name: "products" })).toHaveCount(0);
  await dialog.getByRole("button", { name: "orders", exact: true }).click();
  await expect(dialog).toContainText("orders.customer_id");
  await page.keyboard.press("Escape");
  await page.getByTitle("Refresh schema").click();
  await expect(page.getByRole("status")).toContainText("No changes");
  await page.getByLabel("Ask Pilot AI").fill("List IDs");
  await page.getByTitle("Review model input").click();
  await expect(dialog.getByText("Preview input")).toBeDisabled();
  await dialog.getByLabel("orders", { exact: true }).check();
  await click("Preview input");
  const payload = page.getByTestId("payload");
  await expect(payload).toContainText("List IDs");
  await expect(payload).not.toContainText("customers");
  await dialog.getByLabel("customers", { exact: true }).check();
  await expect(payload).toHaveCount(0);
  await click("Preview input");
  await expect(payload).toContainText("customers");
  await expect(dialog).toContainText("Preview only");
});
