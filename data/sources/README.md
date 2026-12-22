# Evidence sources

Put `.txt`, `.md` or `.pdf` files here (subfolders are fine), then run:

    python -m rag.ingest_sources

The Opponent retrieves from these before each turn and cites them as [E1], [E2].
When nothing here is relevant to a debate, Wikipedia is used as a fallback
(once per debate; turn it off with WIKIPEDIA_ENABLED=false in .env).

Files in this folder are not committed, except this README.
