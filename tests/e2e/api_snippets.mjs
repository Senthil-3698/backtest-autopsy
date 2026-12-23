// Runs the landing page's developer snippets (frontend/lib/landing.ts) against a live server, so
// the code a visitor copies is known to work. Needs curl, jq, python3 with requests, and Node 18+.
//   BASE_URL=http://localhost:3000 node tests/e2e/api_snippets.mjs
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const BASE = (process.env.BASE_URL ?? "http://localhost:3000").replace(/\/$/, "");
const here = path.dirname(fileURLToPath(import.meta.url));
const src = fs.readFileSync(path.join(here, "../../frontend/lib/landing.ts"), "utf8");
const block = src.slice(src.indexOf("export const SNIPPETS"));

function snippet(lang) {
  const m = block.match(new RegExp(`\\n  ${lang}: \`([\\s\\S]*?)\`,\\n`));
  if (!m) throw new Error(`snippet ${lang} not found`);
  // Undo template-literal escapes, then fill in the origin exactly as the page does.
  return m[1].replace(/\\`/g, "`").replace(/\\\$/g, "$").replaceAll("__ORIGIN__", BASE);
}

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ba-snippets-"));
const run = (cmd, args, file, code) => {
  fs.writeFileSync(path.join(dir, file), code);
  return execFileSync(cmd, [...args, file], { cwd: dir, encoding: "utf8", timeout: 240_000 }).trim();
};
const expectVerdict = (lang, out) => {
  if (!/completed/.test(out) || !/Strong Evidence/.test(out)) throw new Error(`${lang}: unexpected output\n${out}`);
  console.log(`• ${lang}: ${out.replace(/\s+/g, " ").slice(0, 120)}`);
};
const expectPdf = (lang) => {
  const pdf = fs.readFileSync(path.join(dir, "report.pdf"));
  if (pdf.subarray(0, 5).toString() !== "%PDF-") throw new Error(`${lang}: report.pdf is not a PDF`);
  fs.rmSync(path.join(dir, "report.pdf"));
};

expectVerdict("curl", run("bash", ["-eo", "pipefail"], "run.sh", snippet("curl")));
expectPdf("curl");
const py = process.env.PYTHON ?? "python3";
expectVerdict("python", run(py, [], "run.py", snippet("python")));
expectPdf("python");
expectVerdict("javascript", run("node", [], "run.mjs", snippet("javascript")));
fs.rmSync(dir, { recursive: true, force: true });
console.log("API snippets passed");
