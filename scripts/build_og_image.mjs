// Draws the link-preview image (frontend/app/opengraph-image.png, 1200x630) from the landing
// page's showcase data, so the curve and verdict are real engine output on a synthetic sample.
// Usage: node scripts/build_og_image.mjs   (needs the `playwright` package and Chromium)
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const { chromium } = createRequire(import.meta.url)("playwright");
const web = path.join(path.dirname(fileURLToPath(import.meta.url)), "../frontend");
const font = (f) => `data:font/woff2;base64,${fs.readFileSync(path.join(web, "node_modules", f)).toString("base64")}`;
const s = JSON.parse(fs.readFileSync(path.join(web, "public/showcase.json"), "utf8")).samples.find((x) => x.id === "severe-drawdown");

const t0 = Date.parse(s.equity[0][0]);
const t1 = Date.parse(s.equity.at(-1)[0]);
const line = (pts, y0, w, h, lo, hi) => pts.map(([t, v]) => `${(((Date.parse(t) - t0) / (t1 - t0)) * w).toFixed(1)},${(y0 + h - ((v - lo) / (hi - lo)) * h).toFixed(1)}`).join(" ");
const eq = s.equity.map(([, v]) => v);
const dd = s.drawdown.map(([, v]) => v);
const equity = line(s.equity, 0, 470, 190, Math.min(...eq), Math.max(...eq));
const under = line(s.drawdown, 210, 470, 80, Math.min(...dd), 0);
const pct = (v) => `${(v * 100).toFixed(1)}%`;

const html = `<!doctype html><style>
@font-face{font-family:S;src:url(${font("@fontsource-variable/ibm-plex-sans/files/ibm-plex-sans-latin-wght-normal.woff2")});font-weight:100 700}
@font-face{font-family:M;src:url(${font("@fontsource/ibm-plex-mono/files/ibm-plex-mono-latin-500-normal.woff2")})}
*{box-sizing:border-box;margin:0}body{width:1200px;height:630px;background:#090D13;color:#F3F5F8;font:400 22px/1.4 S;display:grid;grid-template-columns:560px 1fr;gap:48px;padding:60px}
h1{font-size:58px;line-height:1.06;letter-spacing:-.03em;font-weight:600;margin-top:64px;text-wrap:balance}.b{font-weight:600;font-size:26px;display:flex;gap:14px;align-items:center}
.t{color:#C7FF55;font-size:25px;font-weight:500;margin-top:34px}.u{color:#929EAE;margin-top:12px}
.p{border:1px solid #263241;background:#0E141D;border-radius:8px;padding:26px 24px;align-self:center}.l{color:#929EAE;font-size:18px}.n{font:500 32px M;margin-top:2px}
.v{color:#FF626E;border:1px solid #FF626E66;background:#FF626E1c;border-radius:5px;padding:5px 12px;font-size:20px;font-weight:600}
</style><div><div class=b>${fs.readFileSync(path.join(web, "app/icon.svg"), "utf8").replace("<svg", '<svg style="width:42px;height:42px"')}Backtest Autopsy</div>
<h1>Your backtest looks profitable. Prove that it deserves to be.</h1><div class=t>Don't trust the backtest. Audit it.</div><div class=u>backtestautopsy.com</div></div>
<div class=p><div style="display:flex;justify-content:space-between;margin-bottom:22px"><div><div class=l>Total return</div><div class=n>${pct(s.stats.total_return)}</div></div><div><div class=l>Sharpe</div><div class=n>${s.stats.sharpe.toFixed(2)}</div></div><div><div class=l>Max drawdown</div><div class=n style="color:#FF626E">${pct(s.stats.max_drawdown)}</div></div></div>
<svg viewBox="0 0 470 292" style="width:100%;display:block"><polyline points="${equity}" fill="none" stroke="#C7FF55" stroke-width="3"/><polygon points="0,210 ${under} 470,210" fill="#FF626E44"/><polyline points="${under}" fill="none" stroke="#FF626E" stroke-width="2"/></svg>
<div style="display:flex;justify-content:space-between;align-items:center;margin-top:22px"><span class=v>${s.outcome_label}</span><span class=l>Synthetic data</span></div></div>`;

const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1200, height: 630 } });
await p.setContent(html);
await p.evaluate(() => document.fonts.ready);
await p.screenshot({ path: path.join(web, "app/opengraph-image.png") });
await b.close();
