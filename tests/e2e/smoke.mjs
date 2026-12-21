// End-to-end smoke test: landing -> sample audit -> every tab -> upload wizard -> PDF.
// Usage: BASE_URL=http://localhost:3000 SHOTS=/tmp/shots node tests/e2e/smoke.mjs
// Requires the `playwright` package and a Chromium/Chrome binary (CHROME_PATH optional).
import { chromium } from "playwright";
import fs from "node:fs";

const BASE = process.env.BASE_URL ?? "http://localhost:3000";
const SHOTS = process.env.SHOTS ?? "";
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
const errors = [];
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await ctx.newPage();
page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
page.on("console", (m) => { if (m.type() === "error") errors.push(`console: ${m.text()}`); });
const shot = async (name, full = true) => { if (SHOTS) { fs.mkdirSync(SHOTS, { recursive: true }); await page.screenshot({ path: `${SHOTS}/${name}.png`, fullPage: full }); } };
const step = (s) => console.log(`• ${s}`);

step("landing");
await page.goto(BASE);
await page.getByRole("heading", { name: "Your Backtest Looks Profitable. But Is It Trustworthy?" }).waitFor();
await page.getByText("Run Your First Autopsy").waitFor();
await page.getByText("robust trend follower").waitFor();
await shot("01-landing");

step("run robust-trend sample from landing");
const card = page.locator("div.rounded-md", { hasText: "robust trend follower" }).last();
await card.getByRole("button", { name: "Run autopsy" }).click();
await page.waitForURL(/\/audits\//);
await page.getByRole("heading", { name: "Integrity assessment" }).waitFor({ timeout: 90_000 });
await page.getByText("SYNTHETIC DATA").first().waitFor();
await shot("02-summary");
for (const t of ["Strategy Analytics", "Risk Laboratory", "Robustness Laboratory", "Bias Diagnostics", "Data & Reproducibility"]) {
  step(`tab ${t}`);
  await page.getByRole("tab", { name: t }).click();
  await page.waitForTimeout(400);
  await shot(`03-${t.replace(/\W+/g, "-").toLowerCase()}`);
}
step("PDF download");
const auditUrl = page.url();
const id = auditUrl.split("/audits/")[1].split("?")[0];
const pdf = await page.request.get(`${BASE}/api/v1/analyses/${id}/report.pdf`);
if (pdf.status() !== 200 || !(await pdf.body()).subarray(0, 4).equals(Buffer.from("%PDF"))) throw new Error("PDF download failed");

step("upload wizard (trade history)");
const rows = ["Trade ID,Symbol,Entry Time,Exit Time,Side,Quantity,Entry Price,Exit Price,Commission,Net P&L"];
for (let i = 0; i < 200; i++) {
  const d = new Date(Date.UTC(2023, 0, 2 + i));
  const e = new Date(d.getTime() + 6 * 3600e3);
  const ep = 100 + (i % 9), win = i % 3 !== 0, xp = win ? ep + 1 : ep - 1.4;
  rows.push(`${i + 1},SYN,${d.toISOString().slice(0, 16).replace("T", " ")},${e.toISOString().slice(0, 16).replace("T", " ")},long,100,${ep.toFixed(2)},${xp.toFixed(2)},1.00,${((xp - ep) * 100 - 1).toFixed(2)}`);
}
rows.push("201,SYN,not a date,2023-08-01 10:00,long,100,100,101,1,99");
const csv = "/tmp/e2e_trades.csv";
fs.writeFileSync(csv, rows.join("\n"));
await page.goto(`${BASE}/autopsy/new`);
await page.locator('input[type="file"]').first().setInputFiles(csv);
await page.getByRole("button", { name: "Validate data" }).waitFor();
await shot("04-mapping");
await page.getByRole("button", { name: "Validate data" }).click();
await page.getByRole("heading", { name: "Data-quality report" }).waitFor();
await page.getByText("invalid timestamp").first().waitFor();
await page.locator("label", { hasText: "Claimed Sharpe" }).locator("input").fill("3.5");
await shot("05-configure");
await page.getByRole("button", { name: "Run autopsy" }).click();
await page.waitForURL(/\/audits\//);
await page.getByRole("heading", { name: "Integrity assessment" }).waitFor({ timeout: 90_000 });
await page.getByRole("heading", { name: "Claimed vs recalculated" }).waitFor();
await shot("06-upload-result");

step("dashboard, reports, settings, lab redirect, docs");
for (const p of ["/overview", "/reports", "/settings", "/docs", "/audits"]) {
  await page.goto(`${BASE}${p}`);
  await page.waitForLoadState("networkidle");
  await shot(`07${p.replace(/\//g, "-")}`);
}
await page.goto(`${BASE}/lab/risk`);
await page.waitForURL(/tab=risk/);

step("light theme + mobile");
await page.goto(auditUrl.split("?")[0]);
await page.getByRole("button", { name: /Switch to (light|dark) theme/ }).click();
await page.getByRole("heading", { name: "Integrity assessment" }).waitFor();
await shot("08-light-summary");
const m = await browser.newContext({ viewport: { width: 390, height: 844 } });
const mp = await m.newPage();
mp.on("pageerror", (e) => errors.push(`mobile pageerror: ${e.message}`));
await mp.goto(BASE);
if (SHOTS) await mp.screenshot({ path: `${SHOTS}/09-mobile-landing.png`, fullPage: false });
await mp.goto(`${BASE}/overview`);
await mp.getByRole("button", { name: "Open menu" }).click();
await mp.getByRole("link", { name: "Risk Laboratory" }).waitFor();
const overflow = await mp.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
if (overflow) errors.push("mobile: horizontal overflow on /overview");

await browser.close();
if (errors.length) {
  console.error("FAILED with browser errors:\n" + errors.join("\n"));
  process.exit(1);
}
console.log("E2E smoke test passed");
