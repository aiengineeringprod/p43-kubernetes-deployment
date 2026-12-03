// Captures the running UI into ../docs/screenshots. Run with: node scripts/screenshots.mjs
// Requires the UI on P43_BASE_URL (default http://127.0.0.1:5243) and Chromium from Playwright.
import { chromium } from "@playwright/test";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const base = process.env.P43_BASE_URL || "http://127.0.0.1:5243";
const out = resolve(dirname(fileURLToPath(import.meta.url)), "../../docs/screenshots");

const browser = await chromium.launch();
const shots = [];
const page = await browser.newPage({ viewport: { width: 1440, height: 1100 }, reducedMotion: "reduce" });

async function shot(name) {
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${out}/${name}.png`, fullPage: true });
  shots.push(name);
}

await page.goto(base);
await page.getByRole("heading", { name: "Deployment Planner" }).waitFor();
await page.getByRole("button", { name: "Check against policy" }).click();
await page.getByRole("heading", { name: "Plan allowed" }).waitFor();
await shot("planner-allowed");

await page.getByLabel("Fixture scenario").selectOption("timeout_after_apply");
await page.getByRole("button", { name: "Roll out this plan" }).click();
await page.getByRole("list", { name: "Rollout attempts" }).getByText("unknown", { exact: true }).waitFor();
await shot("planner-rollout-unknown");

await page.reload();
await page.getByRole("heading", { name: "Deployment Planner" }).waitFor();
await page.getByLabel("Variable 1 source").selectOption("literal");
await page.getByRole("button", { name: "Check against policy" }).click();
await page.getByRole("heading", { name: "Plan denied" }).waitFor();
await shot("planner-denied-inline-secret");

await page.getByRole("button", { name: "Cluster Topology" }).click();
await page.getByRole("heading", { name: "Cluster Topology" }).waitFor();
await page.getByText("Diagram of the manifests, not a live cluster.").waitFor();
await shot("cluster-topology");

await page.getByRole("button", { name: "Scaling Simulator" }).click();
await page.getByRole("button", { name: "Run simulation" }).click();
await page.getByText(/Final replicas:/).waitFor();
await shot("scaling-simulator");

await page.getByRole("button", { name: "Traces & Metrics" }).click();
await page.getByRole("heading", { name: "Prometheus counters" }).waitFor();
await shot("traces-metrics");

await page.getByRole("button", { name: "About this Project" }).click();
await page.getByRole("heading", { name: "About this Project" }).waitFor();
await shot("about-project");

await page.getByRole("button", { name: "Code Explained" }).click();
await page.getByText("Read the code that is actually running").waitFor();
await page.getByRole("tab", { name: "policy.py" }).click();
await page.waitForTimeout(400);
await shot("code-explained");

await page.getByRole("button", { name: "Term Glossary" }).click();
await page.getByRole("heading", { name: "Term Glossary" }).waitFor();
await shot("term-glossary");

await page.getByRole("button", { name: "Check My Understanding" }).click();
await page.getByRole("heading", { name: "Check My Understanding" }).waitFor();
await shot("check-my-understanding");

await browser.close();
console.log(`captured ${shots.length} screenshots: ${shots.join(", ")}`);
