import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool) -> bool:

    value = os.getenv(name)

    if value is None:
        return default

    return value.strip().lower() in ("1", "true", "yes", "on")


# Local ONNX model via fastembed: no GPU, no API key, no quota.
EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "BAAI/bge-small-en-v1.5",
)

# Memory caps for small hosts (512 MB): ONNX threads and batch size.
# Unset threads = onnxruntime's default (all cores), fine locally.
EMBEDDING_THREADS = int(os.getenv("EMBEDDING_THREADS", "0")) or None
EMBEDDING_BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", "32"))

# Kept inside the project (gitignored) so the ~70 MB model
# is not re-downloaded whenever the OS clears its temp folder.
EMBEDDING_CACHE_DIR = os.getenv(
    "EMBEDDING_CACHE_DIR",
    str(PROJECT_ROOT / ".cache" / "fastembed"),
)

# Drop .txt, .md or .pdf files here, then run
# python -m rag.ingest_sources
SOURCES_DIR = Path(
    os.getenv(
        "RAG_SOURCES_DIR",
        str(PROJECT_ROOT / "data" / "sources"),
    )
)

DEFAULT_COLLECTION = "default"

RAG_TOP_K = int(os.getenv("RAG_TOP_K", "4"))

# Cosine similarity below this is treated as "not relevant".
# bge-small scores unrelated text around 0.35-0.5.
RAG_MIN_SCORE = float(os.getenv("RAG_MIN_SCORE", "0.6"))

# Fewer relevant chunks than this triggers the Wikipedia fallback.
RAG_MIN_RESULTS = int(os.getenv("RAG_MIN_RESULTS", "2"))

CHUNK_MAX_CHARS = 900
CHUNK_OVERLAP_CHARS = 150

WIKIPEDIA_ENABLED = _env_bool("WIKIPEDIA_ENABLED", True)
WIKIPEDIA_LANGUAGE = os.getenv("WIKIPEDIA_LANGUAGE", "en")
WIKIPEDIA_MAX_ARTICLES = 3

# Long articles are cut so one fallback stays a few seconds of CPU.
WIKIPEDIA_MAX_CHARS_PER_ARTICLE = 12000

WIKIPEDIA_USER_AGENT = "ArguMind/0.1 (educational debate project)"
