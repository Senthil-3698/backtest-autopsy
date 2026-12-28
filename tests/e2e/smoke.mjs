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
// The wizard's first step: choose the evidence, then the file picker appears.
const openUpload = async (kind) => {
  await page.goto(`${BASE}/autopsy/new`);
  await page.getByRole("radio", { name: kind }).click();
  await page.getByRole("button", { name: "Continue to upload" }).click();
};
const reviewAndRun = async () => {
  await page.getByRole("button", { name: "Review audit" }).click();
  await page.getByRole("button", { name: "Run autopsy" }).click();
};

step("landing");
await page.goto(BASE);
await page.getByRole("heading", { name: "Your backtest looks profitable. Prove that it deserves to be." }).waitFor();
const launch = page.locator("#launch");
await launch.getByRole("link", { name: "Run your first autopsy" }).waitFor();
await page.locator("article[data-sample]", { hasText: "robust trend follower" }).last().waitFor();
await page.getByRole("tablist", { name: "Sample audits" }).waitFor();
await shot("01-landing");

step("search engines: public pages listed, private pages kept out, preview image served");
{
  const get = (p) => page.request.get(`${BASE}${p}`);
  if (!/Sitemap: https?:/.test(await (await get("/robots.txt")).text())) errors.push("robots.txt has no sitemap");
  const map = await (await get("/sitemap.xml")).text();
  if (!map.includes("/docs</loc>") || /\/(audits|shared|overview)/.test(map)) errors.push("sitemap lists the wrong pages");
  for (const p of ["/overview", "/audits/x", "/shared/x"]) if (!/noindex/.test((await get(p)).headers()["x-robots-tag"] ?? "")) errors.push(`${p} can be indexed`);
  for (const p of ["/", "/docs"]) if ((await get(p)).headers()["x-robots-tag"]) errors.push(`${p} cannot be indexed`);
  if ((await get("/opengraph-image.png")).headers()["content-type"] !== "image/png") errors.push("link preview image missing");
}

step("landing launcher, gallery filter and inspect dialog");
const launcher = page.getByRole("tablist", { name: "Evidence type" });
await launcher.getByRole("tab", { name: /Price bars|Bars/ }).click();
if ((await launch.getByRole("link", { name: "Run your first autopsy" }).getAttribute("href")) !== "/autopsy/new?kind=ohlcv") errors.push("launcher link does not carry the workflow");
await launcher.getByRole("tab", { name: "Trades" }).click();
await page.getByRole("tablist", { name: "Filter samples" }).getByRole("tab", { name: "ML signals" }).click();
await page.locator("article[data-sample]", { hasText: "robust trend follower" }).waitFor({ state: "detached" });
await page.getByRole("tablist", { name: "Filter samples" }).getByRole("tab", { name: "All" }).click();
await page.locator("article[data-sample]", { hasText: /overfitted strategy/i }).getByRole("button", { name: /Inspect/ }).click();
const dlg = page.getByRole("dialog", { name: /overfitted strategy/i });
await dlg.getByText("Synthetic data.").waitFor();
await dlg.getByText("Audit configuration").waitFor();
await page.keyboard.press("Escape");
await dlg.waitFor({ state: "hidden" });

step("run robust-trend sample from landing");
const card = page.locator("article[data-sample]", { hasText: "robust trend follower" }).last();
await card.getByRole("button", { name: "Run autopsy" }).click();
await page.waitForURL(/\/audits\//);
await page.getByRole("heading", { name: "Integrity assessment" }).waitFor({ timeout: 90_000 });
await page.getByText("Synthetic data.").first().waitFor();
await shot("02-summary");
step("sample report offers the visitor's own upload");
const sampleUrl = page.url();
await page.getByRole("heading", { name: "This is a sample. Now check your own trades." }).waitFor();
await page.getByRole("link", { name: "Upload your trades" }).click();
await page.waitForURL(/\/autopsy\/new\?kind=trades/);
await page.locator('input[type="file"]').first().waitFor({ state: "attached" });
await page.goto(sampleUrl);
await page.getByRole("heading", { name: "Integrity assessment" }).waitFor();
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
await openUpload(/Trade history/);
await page.locator('input[type="file"]').first().setInputFiles(csv);
await page.getByRole("button", { name: "Validate data" }).waitFor();
await shot("04-mapping");
await page.getByRole("button", { name: "Validate data" }).click();
await page.getByRole("heading", { name: "Data-quality report" }).waitFor();
await page.getByText("invalid timestamp").first().waitFor();
await page.getByRole("button", { name: "Continue to configuration" }).click();
await page.locator("label", { hasText: "Claimed Sharpe" }).locator("input").fill("3.5");
await shot("05-configure");
await reviewAndRun();
await page.waitForURL(/\/audits\//);
await page.getByRole("heading", { name: "Integrity assessment" }).waitFor({ timeout: 90_000 });
await page.getByRole("heading", { name: "Claimed vs recalculated" }).waitFor();
await shot("06-upload-result");

step("platform import: TradingView list of trades");
const tv = ["Trade #,Type,Signal,Date/Time,Price USD,Contracts,Profit USD,Profit %,Cum. Profit USD"];
for (let i = 40; i >= 1; i--) { // newest first, exit row before entry, like the real export
  const d = new Date(Date.UTC(2023, 0, 2 + 2 * i)).toISOString().slice(0, 10);
  const ep = 100 + (i % 7), xp = i % 3 ? ep + 1.5 : ep - 1, side = i % 4 ? "long" : "short";
  const pnl = ((side === "long" ? xp - ep : ep - xp) * 10).toFixed(2);
  tv.push(`${i},Exit ${side},X,${d} 15:30,${xp.toFixed(2)},10,${pnl},0,0`, `${i},Entry ${side},E,${d} 09:30,${ep.toFixed(2)},10,${pnl},0,0`);
}
const tvFile = "/tmp/e2e_tradingview.csv";
fs.writeFileSync(tvFile, tv.join("\n"));
await openUpload(/Trade history/);
await page.locator('input[type="file"]').first().setInputFiles(tvFile);
await page.getByText("Recognised: TradingView Strategy Tester (List of trades)").waitFor();
await page.getByText("80 source rows became 40 trades").first().waitFor();
await page.getByRole("button", { name: "Validate data" }).click();
await page.getByRole("heading", { name: "Data-quality report" }).waitFor();
await page.getByRole("button", { name: "Continue to configuration" }).click();
await reviewAndRun();
await page.waitForURL(/\/audits\//);
await page.getByRole("heading", { name: "Integrity assessment" }).waitFor({ timeout: 90_000 });
await page.getByRole("tab", { name: "Data & Reproducibility" }).click();
await page.getByText("Imported from TradingView Strategy Tester (List of trades)").waitFor();

step("platform import: MetaTrader 5 HTML report (UTF-16, as the terminal saves it)");
{
  // Synthetic Deals table: 3 round trips on one symbol. Checks the wizard accepts .htm files.
  const cells = (xs) => `<tr>${xs.map((x) => `<td>${x}</td>`).join("")}</tr>`;
  const rows = [cells(["Time", "Deal", "Symbol", "Type", "Direction", "Volume", "Price", "Order", "Commission", "Swap", "Profit", "Balance", "Comment"]),
    cells(["2024.01.02 00:00:00", 1, "", "balance", "", "", "", "", 0, 0, 10000, 10000, ""])];
  let deal = 2, bal = 10000;
  for (let d = 0; d < 3; d++) {
    const pnl = d === 1 ? -200 : 300; bal += pnl - 14;
    rows.push(cells([`2024.01.${String(3 + 2 * d).padStart(2, "0")} 10:00:00`, deal, "EURUSD", "buy", "in", "1.00", "1.10000", deal++, "-7.00", 0, 0, bal + pnl - 7, ""]));
    rows.push(cells([`2024.01.${String(4 + 2 * d).padStart(2, "0")} 10:00:00`, deal, "EURUSD", "sell", "out", "1.00", (1.1 + pnl / 100000).toFixed(5), deal++, "-7.00", 0, pnl, bal, ""]));
  }
  const html = `<html><body><table><tr><th colspan=13><b>Deals</b></th></tr>${rows.join("")}</table></body></html>`;
  const mt5File = "/tmp/e2e_synthetic_ReportTester.htm";
  fs.writeFileSync(mt5File, Buffer.concat([Buffer.from([0xff, 0xfe]), Buffer.from(html, "utf16le")]));
  await openUpload(/Trade history/);
  await page.locator('input[type="file"]').first().setInputFiles(mt5File);
  await page.getByText("Recognised: MetaTrader 5 Strategy Tester (Deals)").waitFor();
}

step("a file just over the upload limit is refused at once, not after a proxy timeout");
{
  const m = await (await page.request.get(`${BASE}/api/v1/meta`)).json();
  const big = Buffer.alloc(Math.ceil((m.max_upload_mb + 1) * 1048576), "1,2\n");
  const t0 = Date.now();
  const r = await page.request.post(`${BASE}/api/v1/datasets`, { headers: { origin: BASE }, multipart: { kind: "returns", file: { name: "too_big.csv", mimeType: "text/csv", buffer: big } }, timeout: 180_000 });
  const secs = (Date.now() - t0) / 1000;
  if (r.status() !== 413) errors.push(`oversized upload: expected 413, got ${r.status()}`);
  // The time includes sending the file, which on a slow home connection takes tens of seconds; the
  // bug this guards against hung for the proxy's 300 s timeout. Allow for slow uplinks.
  if (secs > 120) errors.push(`oversized upload took ${secs.toFixed(1)} s to be refused`);
}

step("returns audit with an uploaded variant grid");
{
  // deterministic synthetic grid: 8 parameterised variants (4 lookbacks x 2 thresholds) of noise with a small drift (labelled synthetic in the file name)
  let seed = 7; // mulberry32: exact 32-bit integer arithmetic
  const rnd = () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296 - 0.5; };
  const days = [];
  for (let d = new Date(Date.UTC(2021, 0, 4)); days.length < 300; d = new Date(d.getTime() + 864e5)) if (d.getUTCDay() % 6 !== 0) days.push(d.toISOString().slice(0, 10));
  const grid = days.map(() => Array.from({ length: 8 }, () => 0.0003 + rnd() * 0.02));
  fs.writeFileSync("/tmp/e2e_synthetic_grid.csv", ["date," + Array.from({ length: 8 }, (_, j) => `lookback=${10 * ((j % 4) + 1)}|z=${j < 4 ? 1 : 2}`).join(","), ...days.map((d, i) => d + "," + grid[i].map((x) => x.toFixed(6)).join(","))].join("\n"));
  fs.writeFileSync("/tmp/e2e_synthetic_returns.csv", ["date,return", ...days.map((d, i) => `${d},${grid[i][2].toFixed(6)}`)].join("\n"));
}
await openUpload(/Return series/);
await page.locator('input[type="file"]').first().setInputFiles("/tmp/e2e_synthetic_returns.csv");
await page.getByRole("button", { name: "Validate data" }).click();
await page.getByRole("heading", { name: "Data-quality report" }).waitFor();
await page.getByRole("button", { name: "Continue to configuration" }).click();
await page.getByLabel("Trial grid CSV").setInputFiles("/tmp/e2e_synthetic_grid.csv");
await page.getByText("Usable variants").waitFor();
await page.locator("label", { hasText: "Which variant is the strategy being audited?" }).locator("select").selectOption("lookback=30|z=1");
await shot("06b-grid-configure");
await reviewAndRun();
await page.waitForURL(/\/audits\//);
await page.getByRole("heading", { name: "Integrity assessment" }).waitFor({ timeout: 90_000 });
await page.getByRole("tab", { name: "Robustness Laboratory" }).click();
await page.getByText("Uploaded variant grid").first().waitFor();
await page.getByText("Probability of Backtest Overfitting").first().waitFor();
// parameter-aware grid: names like lookback=30|z=1 enable walk-forward re-selection and the heatmap
await page.getByRole("heading", { name: "Walk-forward validation" }).waitFor();
await page.getByText("Centre of the neighbourhood").first().waitFor();
await page.getByText("across the parameter grid").first().waitFor();
await shot("06c-grid-result");

step("compare audits");
await page.goto(`${BASE}/audits`);
const boxes = page.getByRole("checkbox", { name: /Select .* for comparison/ });
await boxes.nth(0).check();
await boxes.nth(1).check();
await page.getByRole("link", { name: /Compare \(2\)/ }).click();
await page.waitForURL(/\/compare\?ids=/);
await page.getByRole("heading", { name: "Findings by check" }).waitFor();
await page.getByText("Growth of 1").first().waitFor();
await shot("06d-compare");

step("multi-asset portfolio sample");
await page.goto(BASE);
await page.locator("article[data-sample]", { hasText: "multi-asset trend portfolio" }).last().getByRole("button", { name: "Run autopsy" }).click();
await page.waitForURL(/\/audits\//);
await page.getByRole("heading", { name: "Integrity assessment" }).waitFor({ timeout: 120_000 });
await page.getByRole("tab", { name: "Strategy Analytics" }).click();
await page.getByRole("heading", { name: "Portfolio sleeves" }).waitFor();
await page.getByRole("cell", { name: "SYN-04" }).waitFor();
await page.getByRole("heading", { name: "Point-in-time index membership" }).waitFor();
await page.getByText("SYN-11, SYN-12, SYN-13, SYN-14").first().waitFor();
await page.getByRole("tab", { name: "Bias Diagnostics" }).click();
await page.getByText("Universe history (survivorship evidence)").first().waitFor();
await shot("06e-portfolio");

step("ranking portfolio sample");
await page.goto(BASE);
await page.locator("article[data-sample]", { hasText: "monthly momentum ranking" }).last().getByRole("button", { name: "Run autopsy" }).click();
await page.waitForURL(/\/audits\//);
await page.getByRole("heading", { name: "Integrity assessment" }).waitFor({ timeout: 180_000 });
await page.getByRole("tab", { name: "Strategy Analytics" }).click();
await page.getByRole("heading", { name: "Ranking portfolio" }).waitFor();
await page.getByText("enforced: members only").first().waitFor();
await page.getByRole("heading", { name: "Effect of index membership" }).or(page.getByText("Effect of index membership")).first().waitFor();
await page.getByText("Cumulative rank IC of the ranking score").first().waitFor();
await page.getByRole("heading", { name: "Recent rebalances" }).waitFor();
await shot("06e2-ranking");
await page.getByRole("tab", { name: "Bias Diagnostics" }).click();
await page.getByText("Ranking score versus subsequent returns").first().waitFor();

step("ML signal sample");
await page.goto(BASE);
await page.locator("article[data-sample]", { hasText: "leaky ML signal" }).last().getByRole("button", { name: "Run autopsy" }).click();
await page.waitForURL(/\/audits\//);
await page.getByRole("heading", { name: "Integrity assessment" }).waitFor({ timeout: 120_000 });
await page.getByText("Headline signal statistics").first().waitFor();
if (await page.getByRole("tab", { name: "Risk Laboratory" }).count()) throw new Error("performance tabs shown for an ML audit");
await shot("06f-ml-summary");
await page.getByRole("tab", { name: "Signal Laboratory" }).click();
await page.getByRole("heading", { name: "Cross-validation leakage probe" }).waitFor();
await page.getByText("mirrors the label").first().waitFor();
await page.getByText("Shuffled k-fold beats every honest path.").first().waitFor();
await shot("06g-ml-signal-lab");
const mlId = page.url().split("/audits/")[1].split("?")[0];
const mlPdf = await page.request.get(`${BASE}/api/v1/analyses/${mlId}/report.pdf`);
if (mlPdf.status() !== 200 || (await mlPdf.body()).subarray(0, 4).toString() !== "%PDF") throw new Error("ML PDF download failed");

step("cross-sectional ML panel sample");
await page.goto(BASE);
await page.locator("article[data-sample]", { hasText: "cross-sectional ML factor" }).last().getByRole("button", { name: "Run autopsy" }).click();
await page.waitForURL(/\/audits\//);
await page.getByRole("heading", { name: "Integrity assessment" }).waitFor({ timeout: 180_000 });
await page.getByText("Symbols").first().waitFor();
await page.getByRole("tab", { name: "Signal Laboratory" }).click();
await page.getByRole("heading", { name: "Quintile spread" }).waitFor();
await page.getByText("Cumulative rank IC").first().waitFor();
await shot("06h-ml-panel");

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
await mp.getByRole("link", { name: "Risk Laboratory", exact: true }).waitFor();
for (const p of ["/overview", "/", "/audits", "/autopsy/new", "/reports", "/settings", "/docs"]) {
  await mp.goto(`${BASE}${p}`);
  await mp.waitForLoadState("networkidle");
  if (await mp.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1)) errors.push(`mobile: horizontal overflow on ${p}`);
}

step("access key: open the same audits on a second device");
await page.goto(`${BASE}/settings`);
await page.getByRole("button", { name: "Show my access key" }).click();
const key = (await page.getByLabel("Your access key").textContent()).trim();
if (!/^[A-Za-z0-9_-]{40,64}$/.test(key)) errors.push("access key not shown");
await mp.goto(`${BASE}/settings`);
await mp.getByLabel("Use a key from another device").fill(key);
await mp.getByRole("button", { name: "Use this key" }).click();
await mp.getByText(/This browser now uses that key/).waitFor();
await mp.goto(`${BASE}/audits`);
await mp.getByText("robust trend follower", { exact: false }).first().waitFor();

await browser.close();
if (errors.length) {
  console.error("FAILED with browser errors:\n" + errors.join("\n"));
  process.exit(1);
}
console.log("E2E smoke test passed");
