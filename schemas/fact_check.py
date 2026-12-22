from enum import Enum

from pydantic import BaseModel, Field


class Verdict(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    MISLEADING = "misleading"
    UNVERIFIED = "unverified"


class ClaimCheck(BaseModel):

    claim: str = Field(description="The factual claim, quoted or paraphrased.")
    verdict: Verdict
    explanation: str = Field(
        description="One or two sentences: what the sources say."
    )
    sources: list[str] = Field(
        default_factory=list,
        description="URLs or source titles taken from tool results.",
    )


class FactCheckReport(BaseModel):

    checks: list[ClaimCheck] = Field(default_factory=list)
    summary: str = ""
