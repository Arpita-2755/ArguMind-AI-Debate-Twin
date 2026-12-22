from pydantic import BaseModel, Field

from config.rag import DEFAULT_COLLECTION, RAG_MIN_SCORE
from services.evidence_retrieval_service import EvidenceRetrievalService
from tools.base import BaseTool


class EvidenceSearchArgs(BaseModel):
    query: str = Field(
        min_length=2,
        max_length=300,
        description="What to look for in the debate's evidence library.",
    )


class EvidenceSearchTool(BaseTool):
    """The RAG store (your sources + cached Wikipedia) as a tool."""

    name = "search_evidence"
    description = (
        "Search the debate's evidence library (the user's own sources "
        "and saved Wikipedia articles) for passages about a claim."
    )
    args_schema = EvidenceSearchArgs
    timeout_seconds = 30.0
    max_output_chars = 3000

    def __init__(
        self,
        collection: str = DEFAULT_COLLECTION,
        min_score: float = RAG_MIN_SCORE,
    ):
        self.collection = collection
        self.min_score = min_score

    def run(self, args: EvidenceSearchArgs) -> str:

        evidence = EvidenceRetrievalService.retrieve(
            args.query,
            self.collection,
            top_k=3,
            min_score=self.min_score,
        )

        if not evidence:
            return "No relevant passages in the evidence library."

        return "\n\n".join(
            f"[{number}] {item.title} ({item.source}), "
            f"relevance {item.relevance_score:.2f}\n{item.content}"
            for number, item in enumerate(evidence, start=1)
        )
