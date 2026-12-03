# Kaam web app

The Next.js frontend. See the [root README](../README.md) for the whole system: setup, API and security notes.

```bash
npm install
npm run dev          # http://localhost:3000, expects the API on http://localhost:8000
```

- Set `API_INTERNAL_URL` if the API lives elsewhere (e.g. `API_INTERNAL_URL=http://localhost:8001 npm run dev`). Every `/api/*` request is proxied there, so the browser only ever talks to this server.
- `npm run lint`, `npx tsc --noEmit` and `npm run build` are what CI runs.

Layout: `src/app` (routes), `src/components` (shared UI), `src/lib` (API client, auth, data hook, types), `docs/screenshots`.
