# ArguMind frontend

React 19 + TypeScript (strict) + Vite, styled with Tailwind v4. Talks to the
FastAPI backend in the repo root.

## Run it

```bash
npm install
npm run dev            # http://localhost:5173, proxies /api to http://127.0.0.1:8000
```

Start the backend first (`uvicorn app.main:app` in the repo root). To work on the
UI without spending LLM quota, run the backend with a scripted AI instead:

```bash
python -m scripts.dev_fake_api   # same API and database; fake LLM, evidence and search
```

## Scripts

| Command | What it does |
|---|---|
| `npm run dev` | Dev server with the API proxy |
| `npm run build` | Type-check and build to `dist/` (static files, any host) |
| `npm test` | Vitest + Testing Library (jsdom, mocked API) |
| `npm run lint` | oxlint |
| `npm run gen:api` | Regenerate `src/api/schema.d.ts` from `openapi.json` |

After changing the backend's API, refresh the types:

```bash
python -m scripts.export_openapi   # repo root: writes frontend/openapi.json
npm run gen:api                    # frontend/
```

## Screens

- **Sign in / register**: JWT kept in localStorage (no API text is ever rendered as HTML).
- **Debates**: start a debate (topic, side, 1-5 rounds, tool options) and your history.
- **Debate**: live progress stages over server-sent events, each round with your argument,
  the fact check (verdict icon + label + sources), the Opponent's reply with `[E1]` citations
  linked to its evidence, tools used, then the judge's result and reflection.
- **Profile**: Debate DNA, stat tiles, reasoning score over time (chart with a table view),
  and the memories ArguMind keeps, with confidence meters.

## Design notes

Colours come from a validated chart palette (light and dark are separately selected steps,
not an inversion); the theme toggle overrides the OS setting both ways. Verdicts use
reserved status colours and always pair them with an icon and a word. Text and buttons
meet WCAG AA contrast in both themes.

Set `VITE_API_URL` (see `.env.example`) when the API is on another origin.
