import numpy as np

from config.rag import (
    DEFAULT_COLLECTION,
    RAG_MIN_RESULTS,
    RAG_MIN_SCORE,
    RAG_TOP_K,
    WIKIPEDIA_ENABLED,
)
from db.repositories.evidence_chunk_repository import EvidenceChunkRepository
from schemas.evidence import Evidence
from services.embedding_service import EmbeddingService
from services.evidence_ingestion_service import EvidenceIngestionService


class EvidenceRetrievalService:

    # At most this many chunks from one document, so a single long
    # source can't crowd out everything else.
    MAX_PER_SOURCE = 2

    @classmethod
    def retrieve(
        cls,
        query: str,
        collection: str = DEFAULT_COLLECTION,
        top_k: int = RAG_TOP_K,
        min_score: float = RAG_MIN_SCORE,
    ) -> list[Evidence]:

        chunks, matrix = EvidenceChunkRepository.load_collection(collection)

        if not chunks:
            return []

        query_vector = EmbeddingService.embed_query(query)

        # Rows and query are L2-normalised, so the dot product is cosine.
        scores = matrix @ query_vector

        results = []
        per_source = {}

        for index in np.argsort(-scores):

            score = float(scores[index])

            if score < min_score or len(results) >= top_k:
                break

            chunk = chunks[index]

            if per_source.get(chunk.source, 0) >= cls.MAX_PER_SOURCE:
                continue

            per_source[chunk.source] = per_source.get(chunk.source, 0) + 1

            results.append(
                Evidence(
                    source=chunk.source,
                    title=chunk.title,
                    source_type=chunk.source_type,
                    content=chunk.content,
                    relevance_score=round(score, 4),
                )
            )

        return results

    @staticmethod
    def build_query(topic: str, user_argument: str | None) -> str:

        if not user_argument:
            return topic

        return f"{topic}\n{user_argument}"

    @classmethod
    def retrieve_for_turn(
        cls,
        topic: str,
        user_argument: str | None,
        collection: str = DEFAULT_COLLECTION,
        allow_wikipedia: bool = WIKIPEDIA_ENABLED,
        min_score: float = RAG_MIN_SCORE,
    ) -> tuple[list[Evidence], bool]:
        """
        Retrieve evidence for one debate turn.

        Falls back to Wikipedia when the stored corpus has fewer than
        RAG_MIN_RESULTS relevant chunks. Returns (evidence, used_wikipedia)
        so the caller can avoid fetching again in later rounds.
        """

        query = cls.build_query(topic, user_argument)

        evidence = cls.retrieve(query, collection, min_score=min_score)

        if len(evidence) >= RAG_MIN_RESULTS or not allow_wikipedia:
            return evidence, False

        try:
            EvidenceIngestionService.ingest_wikipedia(topic, collection)
        except Exception as error:
            # Evidence is optional: a network failure must not end a debate.
            print(f"Wikipedia fallback failed: {error}")
            return evidence, False

        return cls.retrieve(query, collection, min_score=min_score), True
