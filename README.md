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
