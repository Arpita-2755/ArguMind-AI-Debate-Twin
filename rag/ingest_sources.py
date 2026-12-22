"""
Ingest your own evidence into the RAG store.

    python -m rag.ingest_sources                 # data/sources/
    python -m rag.ingest_sources path/to/folder
    python -m rag.ingest_sources --wikipedia "Should AI replace software engineers?"

Safe to re-run: text already stored is skipped, so only new or edited
files are embedded.
"""

import sys
from pathlib import Path

from config.rag import SOURCES_DIR
from services.evidence_ingestion_service import EvidenceIngestionService


def main(args: list[str]) -> None:

    if args[:1] == ["--wikipedia"]:

        topic = " ".join(args[1:]).strip()

        if not topic:
            raise SystemExit("Usage: --wikipedia \"debate topic\"")

        added = EvidenceIngestionService.ingest_wikipedia(topic)
        print(f"Stored {added} new chunks from Wikipedia for: {topic}")
        return

    folder = Path(args[0]) if args else SOURCES_DIR

    if not folder.exists():
        raise SystemExit(f"Folder not found: {folder}")

    print(f"Ingesting sources from {folder} ...")

    added = EvidenceIngestionService.ingest_folder(folder)

    print(f"Stored {added} new chunks.")


if __name__ == "__main__":
    main(sys.argv[1:])
