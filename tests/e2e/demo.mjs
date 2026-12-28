// Public-demo check: uploads are switched off, samples still run end to end.
// Usage: BASE_URL=http://localhost:3000 node tests/e2e/demo.mjs   (API started with BA_DEMO_MODE=true)
import { chromium } from "playwright";

const BASE = process.env.BASE_URL ?? "http://localhost:3000";
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
const page = await browser.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
page.on("console", (m) => { if (m.type() === "error") errors.push(`console: ${m.text()}`); });

await page.goto(`${BASE}/autopsy/new`);
await page.getByRole("heading", { name: "Uploads are switched off on this public demo" }).waitFor();
if (await page.locator('input[type="file"]').count()) errors.push("upload input visible in demo mode");
const up = await page.request.post(`${BASE}/api/v1/datasets`, { multipart: { file: { name: "t.csv", mimeType: "text/csv", buffer: Buffer.from("a,b\n1,2\n") } } });
if (up.status() !== 403) errors.push(`upload returned ${up.status()}, expected 403`);

await page.goto(BASE);
await page.getByText("Uploads are off on this demo").waitFor();
const card = page.locator("article[data-sample]", { hasText: "robust trend follower" }).last();
await card.getByRole("button", { name: "Run autopsy" }).click();
await page.waitForURL(/\/audits\//);
await page.getByRole("heading", { name: "Integrity assessment" }).waitFor({ timeout: 180_000 });
await page.getByText("Synthetic data.").first().waitFor();
if (await page.getByRole("link", { name: "Upload your trades" }).count()) errors.push("upload prompt visible in demo mode");

await browser.close();
if (errors.length) {
  console.error("FAILED:\n" + errors.join("\n"));
  process.exit(1);
}
console.log("Demo-mode check passed");
