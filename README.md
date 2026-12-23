# ArguMind

An adaptive AI Debate Twin that learns how users think through persistent memory, evidence retrieval (RAG), and tool calling.

## Features

- AI Debate
- Long-term Memory
- RAG
- Tool Calling
- Debate Analytics
## Evidence retrieval (RAG)

Before each Opponent turn, ArguMind retrieves evidence for the topic and the
user's current argument, and the Opponent cites it inline as `[E1]`, `[E2]`.
Without evidence, the Opponent argues from logic only and may not state
numbers or studies.

- **Your sources:** put `.txt`, `.md` or `.pdf` files in `data/sources/` and run
  `python -m rag.ingest_sources`. Re-running only embeds new or changed text.
- **Wikipedia fallback:** when your sources have fewer than 2 relevant chunks,
  Wikipedia articles for the topic are fetched once per debate and cached.
  Set `WIKIPEDIA_ENABLED=false` in `.env` to turn it off.
- **Embeddings:** `BAAI/bge-small-en-v1.5` via fastembed (local ONNX on CPU,
  no API key, ~70 MB downloaded into `.cache/` on first use).
- **Storage:** chunks and embeddings live in PostgreSQL (`evidence_chunks`);
  cosine similarity is computed in numpy. Chunks below 0.6 similarity are
  ignored. This suits a corpus of thousands of chunks; pgvector can replace
  the numpy search later without changing the services.

Tests: `python -m tests.test_rag_pipeline` and
`python -m tests.test_opponent_evidence` (offline, run in CI);
`python -m tests.test_rag_live` (real model, Wikipedia and one LLM call).

## Tool calling

Two agents use tools through native function calling (Groq and NVIDIA in the
OpenAI format, Gemini with function declarations). Tool conversations are kept
in a provider-neutral format, so the LLM router can fall back to another
provider at any step.

**Each round:** user argument → **Fact-Checker** → evidence (RAG) → **Opponent**.

- **Fact-Checker** picks up to 3 checkable claims in the user's argument (not
  opinions or predictions), checks them with tools, and rates each one
  supported / contradicted / misleading / unverified, with sources. A verdict
  may only cite sources that appeared in a successful tool result; a firm
  verdict without one is downgraded to unverified.
- **Opponent** sees the fact check and may call up to 2 tools for a fact that
  decides a point. It cites tool results as (Source: ...). If tool calling
  fails, it replies without tools.
- **Judge** sees every round's fact checks when scoring evidence.

| Tool | What it does |
|---|---|
| `search_evidence` | Searches your RAG evidence library |
| `web_search` | DuckDuckGo via `ddgs` (free, no key); falls through several engines when one refuses |
| `wikipedia_lookup` | Introduction of the best-matching Wikipedia article |
| `calculator` | Exact arithmetic with an allow-list parser (no `eval`) |

**Safety:** arguments are validated, every tool has a timeout and an output cap,
errors come back to the model as text, tool output is treated as untrusted data
(prompt-injection rule), each agent has a tool budget, and each loop has a hard
step limit. Groq's rejected tool calls are recovered from its `failed_generation`
where possible.

Switches in `.env`: `FACT_CHECK_ENABLED`, `OPPONENT_TOOLS_ENABLED`,
`WEB_SEARCH_ENABLED` (all default to true).

Tests: `python -m tests.test_tool_calling` and
`python -m tests.test_fact_check_and_tools` (offline, run in CI);
`python -m tests.test_tools_live` (one real round, about 4-8 LLM requests).

## API (FastAPI)

```bash
cp .env.example .env          # fill in keys, DATABASE_URL and JWT_SECRET_KEY
alembic upgrade head          # create or update the schema
uvicorn app.main:app --reload # http://127.0.0.1:8000/docs
```

A database created before migrations existed needs `alembic stamp 0001` once.

| Method | Path | What it does |
|---|---|---|
| POST | `/api/v1/auth/register` | Create an account; returns a JWT |
| POST | `/api/v1/auth/login` | OAuth2 password form (`username` = email) |
| GET | `/api/v1/auth/me` | The signed-in user |
| POST | `/api/v1/debates` | Start a debate (topic, side `for`/`against`, 1-5 rounds, options) → 202 |
| GET | `/api/v1/debates` | Your debates, newest first |
| GET | `/api/v1/debates/{id}` | Plan, rounds (arguments, fact check, evidence, tools), result |
| POST | `/api/v1/debates/{id}/turns` | Send your argument for the current round → 202 |
| POST | `/api/v1/debates/{id}/finish` | End early, or retry judging after a failure → 202 |
| GET | `/api/v1/debates/{id}/events` | Live progress as server-sent events |
| DELETE | `/api/v1/debates/{id}` | Delete a debate (memories it taught are kept) |
| GET | `/api/v1/profile` | Reasoning profile and score history |
| GET | `/api/v1/profile/memories` | What ArguMind remembers about how you reason |
| GET | `/health` | Liveness and database check |

**How a debate runs:** slow work (planning ~5 s, a turn ~20-70 s, judging
~10-60 s) runs in background threads. Requests return 202 at once; the stage
("Fact-checking your claims", "Opponent is replying", ...) is written to
PostgreSQL and streamed by `/events`. The last round is judged automatically,
then the reasoning profile is rebuilt.

```
preparing → awaiting_argument ⇄ processing_turn → finishing → completed
    ↓                                                  ↓
  failed                                          finish_failed (POST /finish retries)
```

- A failed turn (e.g. every LLM provider out of quota) saves nothing and puts
  the debate back to `awaiting_argument` with an error; resend the argument.
- Status changes are atomic, so a double-submitted turn runs once (the other
  gets 409).
- Jobs run inside the API process, so **run one server process**. Debates that
  were running when it stopped are recovered at start-up.
- `/events` needs the `Authorization` header: in a browser, use a fetch-based
  SSE client instead of `EventSource`.
- Limits: 20 debates per user per day (`MAX_DEBATES_PER_DAY`), 3,000 characters
  per argument. Other users' debates return 404.

Tests: `python -m tests.test_api_auth` and `python -m tests.test_api_debates`
(fake LLM, real worker threads and PostgreSQL; both run in CI).

## Frontend (React)

A Vite + React + TypeScript app in [`frontend/`](frontend/README.md): sign in, start a
debate, watch each turn's progress live, read fact checks and cited evidence, and see
your reasoning profile change over time.

```bash
uvicorn app.main:app              # API on :8000 (or: python -m scripts.dev_fake_api)
cd frontend && npm install && npm run dev   # http://localhost:5173
```

`python -m scripts.dev_fake_api` runs the real API with a scripted AI, so the UI can be
developed without LLM quota or network access.

## Deployment

Free hosting: API on Render (Docker), frontend as a Render static site, PostgreSQL on
Neon, all described in [`render.yaml`](render.yaml). Step by step:
[`docs/DEPLOY.md`](docs/DEPLOY.md). Locally, `docker compose up --build` runs the whole
stack on http://localhost:8080.
