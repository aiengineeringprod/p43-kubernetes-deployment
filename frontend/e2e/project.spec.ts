import { expect, test } from "@playwright/test";

test("the Knowledge Base and quiz are reachable from the left menu", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Term Glossary" })).toBeVisible();
  await page.getByRole("button", { name: "Check My Understanding" }).click();
  await expect(page.getByRole("heading", { name: "Check My Understanding" })).toBeVisible();
});

test("a plan is allowed and a rollout reports its outcome", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Check against policy" }).click();
  await expect(page.getByRole("heading", { name: "Plan allowed" })).toBeVisible();
  await page.getByRole("button", { name: "Roll out this plan" }).click();
  await expect(page.getByRole("list", { name: "Rollout attempts" }).getByText("applied", { exact: true })).toBeVisible();
});

test("the topology diagram says it is not a live cluster", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Cluster Topology" }).click();
  await expect(page.getByText("Diagram of the manifests, not a live cluster.")).toBeVisible();
});
