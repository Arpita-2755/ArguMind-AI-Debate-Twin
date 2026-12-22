from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, REAL
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class EvidenceChunkModel(Base):
    """
    Chunks of source documents with their embeddings.

    Embeddings are a plain REAL[] column and similarity is computed in
    numpy, because pgvector is not installed locally. Swapping this
    column for pgvector's vector(384) only touches this model and the
    repository.
    """

    __tablename__ = "evidence_chunks"

    __table_args__ = (
        UniqueConstraint(
            "collection",
            "content_hash",
            name="uq_evidence_chunks_collection_hash",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)

    # "default" for real debates; tests use their own uuid collection.
    collection: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    source: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        index=True,
    )

    source_type: Mapped[str] = mapped_column(String(20), nullable=False)

    title: Mapped[str] = mapped_column(String(300), nullable=False)

    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)

    content: Mapped[str] = mapped_column(Text, nullable=False)

    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    embedding: Mapped[list[float]] = mapped_column(
        ARRAY(REAL),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
