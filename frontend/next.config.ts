import type { NextConfig } from "next";

// The browser talks only to this Next.js origin; API calls are proxied to the FastAPI backend,
// so the owner cookie is first-party and no CORS is needed in production.
const backend = (process.env.BACKEND_URL ?? "http://localhost:8000").replace(/\/+$/, "");
// On Vercel the API lives elsewhere; building without BACKEND_URL would ship a site whose API
// calls go to localhost. Fail the build instead of deploying something broken.
if (process.env.VERCEL && !process.env.BACKEND_URL) {
  throw new Error("Set BACKEND_URL (e.g. https://<your-api>.onrender.com) in the Vercel project before building.");
}

// Content Security Policy for the website. Next.js inlines its bootstrap scripts and the theme
// script, so scripts need 'unsafe-inline'; everything else is limited to this origin. Development
// is left out because the dev server's hot reload needs eval.
const csp = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  "connect-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  // The /api rewrite proxy gives up after 30 s by default. PDF reports and large uploads can take
  // longer on small hosted CPUs; allow up to 5 minutes before returning an error.
  // The proxy also truncates request bodies above 10 MB by default, which made a file just over
  // the upload limit hang until the timeout. Let bodies through so the API answers 413 at once
  // (the API caps uploads itself; this only has to exceed BA_MAX_UPLOAD_MB plus form overhead).
  experimental: { proxyTimeout: 300_000, proxyClientMaxBodySize: "64mb" },
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${backend}/api/:path*` },
      { source: "/health", destination: `${backend}/health` },
    ];
  },
  // The hosted site moved to its own domain. The API and health check stay reachable on the old
  // address, so existing scripts, open tabs and uptime monitors keep working.
  async redirects() {
    return [
      {
        source: "/:path((?!api/|health$).*)",
        has: [{ type: "host", value: "backtest-autopsy.onrender.com" }],
        destination: "https://backtestautopsy.com/:path",
        permanent: true,
      },
    ];
  },
  async headers() {
    return [
      // Private workspace and shared reports: never list them in search results.
      { source: "/:page(overview|audits|autopsy|compare|lab|reports|settings|shared)/:rest*", headers: [{ key: "X-Robots-Tag", value: "noindex, nofollow" }] },
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
          // Ignored by browsers over plain HTTP (local use); enforces HTTPS once served over TLS.
          { key: "Strict-Transport-Security", value: "max-age=31536000" },
          ...(process.env.NODE_ENV === "production" ? [{ key: "Content-Security-Policy", value: csp }] : []),
        ],
      },
    ];
  },
};

export default nextConfig;
