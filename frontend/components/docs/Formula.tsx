import { createElement as h, type ReactNode } from "react";

/** Renders the small subset of TeX used on the Documentation page as MathML, which browsers draw
 * and screen readers announce natively. A maths library would add hundreds of kilobytes for this. */
const SYMBOL: Record<string, [tag: "mi" | "mo" | "mspace", text: string]> = {
  alpha: ["mi", "α"], beta: ["mi", "β"], gamma: ["mi", "γ"], tau: ["mi", "τ"], theta: ["mi", "θ"], sigma: ["mi", "σ"], lambda: ["mi", "λ"], omega: ["mi", "ω"], Phi: ["mi", "Φ"],
  cdot: ["mo", "·"], times: ["mo", "×"], le: ["mo", "≤"], ge: ["mo", "≥"], mid: ["mo", "|"], prod: ["mo", "∏"], sum: ["mo", "∑"], min: ["mi", "min"], max: ["mi", "max"], ln: ["mi", "ln"], quad: ["mspace", ""],
};
const row = (xs: ReactNode[]) => (xs.length === 1 ? xs[0] : h("mrow", null, ...xs));

function parse(src: string): ReactNode {
  let i = 0;
  const skip = () => { while (src[i] === " ") i += 1; };
  const group = (): ReactNode => {
    skip();
    if (src[i] !== "{") return atom();
    i += 1;
    const xs = list("}");
    i += 1;
    return row(xs);
  };
  const raw = () => { const end = src.indexOf("}", i); const t = src.slice(i + 1, end); i = end + 1; return t; };
  const atom = (): ReactNode => {
    skip();
    const c = src[i];
    if (c === "\\" && /[{}]/.test(src[i + 1])) { i += 2; return h("mo", null, src[i - 1]); }
    if (c === "\\") {
      const name = /^[A-Za-z]+/.exec(src.slice(i + 1))![0];
      i += name.length + 1;
      if (name === "text") return h("mtext", null, raw());
      if (name === "frac") { const a = group(); return h("mfrac", null, a, group()); }
      if (name === "sqrt") return h("msqrt", null, group());
      if (name === "hat") return h("mover", { accent: "true" }, group(), h("mo", null, "^"));
      if (name === "bar") return h("mover", { accent: "true" }, group(), h("mo", null, "‾"));
      const [tag, text] = SYMBOL[name];
      return tag === "mspace" ? h("mspace", { width: "1.2em" }) : h(tag, null, text);
    }
    if (c === "{") return group();
    const n = /^[0-9]+(\.[0-9]+)?/.exec(src.slice(i));
    if (n) { i += n[0].length; return h("mn", null, n[0]); }
    i += 1;
    return /[A-Za-z]/.test(c) ? h("mi", null, c) : h("mo", null, c === "-" ? "−" : c);
  };
  const list = (end?: string): ReactNode[] => {
    const xs: ReactNode[] = [];
    for (skip(); i < src.length && src[i] !== end; skip()) {
      const base = atom();
      let sub: ReactNode = null;
      let sup: ReactNode = null;
      for (skip(); src[i] === "_" || src[i] === "^"; skip()) {
        const at = src[i];
        i += 1;
        if (at === "_") sub = group(); else sup = group();
      }
      xs.push(sub && sup ? h("msubsup", null, base, sub, sup) : sub ? h("msub", null, base, sub) : sup ? h("msup", null, base, sup) : base);
    }
    return xs;
  };
  return row(list());
}

export function Formula({ tex, block = false }: { tex: string; block?: boolean }) {
  const math = h("math", { display: block ? "block" : "inline" }, parse(tex));
  return block ? <div className="scroll-x overflow-x-auto rounded-md border border-line bg-bg2 px-4 py-4" tabIndex={0} role="group" aria-label="Formula">{math}</div> : math;
}
