import type { NextConfig } from "next";

// The browser talks only to this Next.js origin; API calls are proxied to the FastAPI backend,
// so the owner cookie is first-party and no CORS is needed in production.
const backend = (process.env.BACKEND_URL ?? "http://localhost:8000").replace(/\/+$/, "");
// On Vercel the API lives elsewhere; building without BACKEND_URL would ship a site whose API
// calls go to localhost. Fail the build instead of deploying something broken.
if (process.env.VERCEL && !process.env.BACKEND_URL) {
  throw new Error("Set BACKEND_URL (e.g. https://<your-api>.onrender.com) in the Vercel project before building.");
}

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${backend}/api/:path*` },
      { source: "/health", destination: `${backend}/health` },
    ];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        ],
      },
    ];
  },
};

export default nextConfig;
