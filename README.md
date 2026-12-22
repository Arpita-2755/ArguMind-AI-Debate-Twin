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
