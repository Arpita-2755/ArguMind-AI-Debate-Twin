from pathlib import Path

from config.rag import DEFAULT_COLLECTION, SOURCES_DIR
from db.repositories.evidence_chunk_repository import EvidenceChunkRepository
from schemas.evidence import EvidenceChunk, SourceDocument
from services.document_loader import DocumentLoader
from services.embedding_service import EmbeddingService
from services.text_chunker import TextChunker
from services.wikipedia_service import WikipediaService


class EvidenceIngestionService:
    """
    Documents -> chunks -> embeddings -> evidence_chunks table.

    Idempotent: chunks whose normalised text is already stored in the
    collection are skipped before embedding, so re-running ingestion
    only costs time for new or changed text.
    """

    @staticmethod
    def chunk_documents(
        documents: list[SourceDocument],
    ) -> list[EvidenceChunk]:

        chunks = []

        for document in documents:

            for index, content in enumerate(
                TextChunker.chunk(document.text)
            ):
                chunks.append(
                    EvidenceChunk(
                        source=document.source,
                        title=document.title,
                        source_type=document.source_type,
                        chunk_index=index,
                        content=content,
                    )
                )

        return chunks

    @classmethod
    def ingest_documents(
        cls,
        documents: list[SourceDocument],
        collection: str = DEFAULT_COLLECTION,
    ) -> int:
        """Returns the number of new chunks stored."""

        chunks = cls.chunk_documents(documents)

        # Drop duplicates inside this batch as well as ones already stored.
        unique = {}

        for chunk in chunks:
            unique.setdefault(
                EvidenceChunkRepository.content_hash(chunk.content),
                chunk,
            )

        stored = EvidenceChunkRepository.existing_hashes(
            collection,
            list(unique),
        )

        new_chunks = [
            chunk
            for content_hash, chunk in unique.items()
            if content_hash not in stored
        ]

        if not new_chunks:
            return 0

        embeddings = EmbeddingService.embed_documents(
            [f"{chunk.title}\n{chunk.content}" for chunk in new_chunks]
        )

        return EvidenceChunkRepository.add_chunks(
            collection,
            new_chunks,
            embeddings,
        )

    @classmethod
    def ingest_folder(
        cls,
        folder: Path = SOURCES_DIR,
        collection: str = DEFAULT_COLLECTION,
    ) -> int:

        return cls.ingest_documents(
            DocumentLoader.load_folder(folder),
            collection,
        )

    @classmethod
    def ingest_wikipedia(
        cls,
        topic: str,
        collection: str = DEFAULT_COLLECTION,
    ) -> int:

        return cls.ingest_documents(
            WikipediaService.fetch_for_topic(topic),
            collection,
        )
