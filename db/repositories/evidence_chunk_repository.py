import hashlib
from datetime import datetime
from uuid import uuid4

import numpy as np
from sqlalchemy import delete, select

from db.database import SessionLocal
from db.models.evidence_chunk import EvidenceChunkModel
from schemas.evidence import EvidenceChunk, SourceType


class EvidenceChunkRepository:

    @staticmethod
    def content_hash(content: str) -> str:

        normalised = " ".join(content.split()).lower()

        return hashlib.sha256(normalised.encode("utf-8")).hexdigest()

    @staticmethod
    def _to_schema(model: EvidenceChunkModel) -> EvidenceChunk:

        return EvidenceChunk(
            source=model.source,
            title=model.title,
            source_type=SourceType(model.source_type),
            chunk_index=model.chunk_index,
            content=model.content,
        )

    @classmethod
    def existing_hashes(
        cls,
        collection: str,
        hashes: list[str],
    ) -> set[str]:

        if not hashes:
            return set()

        with SessionLocal() as session:

            statement = select(EvidenceChunkModel.content_hash).where(
                EvidenceChunkModel.collection == collection,
                EvidenceChunkModel.content_hash.in_(hashes),
            )

            return set(session.scalars(statement).all())

    @classmethod
    def add_chunks(
        cls,
        collection: str,
        chunks: list[EvidenceChunk],
        embeddings: np.ndarray,
    ) -> int:

        if len(chunks) != len(embeddings):
            raise ValueError("Each chunk needs exactly one embedding.")

        now = datetime.now()

        with SessionLocal() as session:

            for chunk, embedding in zip(chunks, embeddings):

                session.add(
                    EvidenceChunkModel(
                        id=str(uuid4()),
                        collection=collection,
                        source=chunk.source,
                        source_type=chunk.source_type.value,
                        title=chunk.title,
                        chunk_index=chunk.chunk_index,
                        content=chunk.content,
                        content_hash=cls.content_hash(chunk.content),
                        embedding=[float(x) for x in embedding],
                        created_at=now,
                    )
                )

            session.commit()

        return len(chunks)

    @classmethod
    def source_exists(cls, collection: str, source: str) -> bool:

        with SessionLocal() as session:

            statement = select(EvidenceChunkModel.id).where(
                EvidenceChunkModel.collection == collection,
                EvidenceChunkModel.source == source,
            ).limit(1)

            return session.scalar(statement) is not None

    @classmethod
    def load_collection(
        cls,
        collection: str,
    ) -> tuple[list[EvidenceChunk], np.ndarray]:
        """All chunks of a collection plus their embedding matrix."""

        with SessionLocal() as session:

            statement = select(EvidenceChunkModel).where(
                EvidenceChunkModel.collection == collection
            ).order_by(
                EvidenceChunkModel.source,
                EvidenceChunkModel.chunk_index,
            )

            models = session.scalars(statement).all()

            chunks = [cls._to_schema(model) for model in models]

            if not models:
                return chunks, np.zeros((0, 0), dtype=np.float32)

            matrix = np.array(
                [model.embedding for model in models],
                dtype=np.float32,
            )

            return chunks, matrix

    @classmethod
    def delete_collection(cls, collection: str) -> int:

        with SessionLocal() as session:

            result = session.execute(
                delete(EvidenceChunkModel).where(
                    EvidenceChunkModel.collection == collection
                )
            )

            session.commit()

            return result.rowcount
