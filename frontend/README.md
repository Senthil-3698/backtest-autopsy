# frontend/

Next.js 16 + React 19 + TypeScript + Tailwind CSS 4 + Recharts 3. All financial numbers come from
the API; the UI only formats them. `/api/*` and `/health` are proxied to `BACKEND_URL`
(default `http://localhost:8000`, read at build time).

```bash
npm ci
npm run dev          # http://localhost:3000
npm run typecheck && npm run build && npm start
```

Layout: `app/` (routes; `(app)/` holds the signed-in-style shell pages), `components/`
(UI kit, charts, audit dashboard), `lib/` (API client and formatting).
