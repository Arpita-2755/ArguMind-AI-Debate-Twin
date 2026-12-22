from enum import Enum

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    FILE = "file"
    WIKIPEDIA = "wikipedia"


class SourceDocument(BaseModel):
    """A whole document before chunking."""

    source: str
    title: str
    source_type: SourceType
    text: str


class EvidenceChunk(BaseModel):
    """One piece of a document, as stored for retrieval."""

    source: str
    title: str
    source_type: SourceType
    chunk_index: int = Field(ge=0)
    content: str


class Evidence(BaseModel):
    """A chunk retrieved for the current argument."""

    source: str
    title: str
    source_type: SourceType
    content: str
    relevance_score: float
