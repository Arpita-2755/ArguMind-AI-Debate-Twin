from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from app.debate_status import DebateStatus
from app.settings import (
    DEFAULT_ROUNDS,
    MAX_ARGUMENT_CHARS,
    MAX_ROUNDS,
    MAX_TOPIC_CHARS,
    MIN_ROUNDS,
)
from schemas.debate_plan import DebatePlan
from schemas.fact_check import FactCheckReport
from schemas.judge_result import JudgeResult
from schemas.reasoning_fingerprint import ReasoningFingerprint
from schemas.reflection import ReflectionResult


class Side(str, Enum):
    FOR = "for"
    AGAINST = "against"


class DebateOptions(BaseModel):
    """Per-debate switches (each also has a server-wide switch)."""

    fact_check: bool = True
    opponent_tools: bool = True
    web_search: bool = True
    wikipedia: bool = True


class CreateDebateRequest(BaseModel):

    topic: str = Field(min_length=5, max_length=MAX_TOPIC_CHARS)
    side: Side = Field(description="The side the user argues; the AI takes the other.")
    rounds: int = Field(default=DEFAULT_ROUNDS, ge=MIN_ROUNDS, le=MAX_ROUNDS)
    options: DebateOptions = Field(default_factory=DebateOptions)


class TurnRequest(BaseModel):

    argument: str = Field(min_length=1, max_length=MAX_ARGUMENT_CHARS)


class DebateSummary(BaseModel):

    id: str
    topic: str
    user_stance: str
    ai_stance: str
    status: DebateStatus
    stage: str | None
    error: str | None
    current_round: int
    total_rounds: int
    winner: str | None
    created_at: datetime
    updated_at: datetime


class DebateList(BaseModel):

    items: list[DebateSummary]
    total: int
    limit: int
    offset: int


class ToolUse(BaseModel):

    agent: str | None
    tool_name: str
    arguments: dict[str, Any]
    ok: bool
    duration_ms: int
    result_preview: str


class RoundOut(BaseModel):

    round_number: int
    phase: str
    user_argument: str
    opponent_argument: str
    fact_check: FactCheckReport | None = None
    evidence_sources: list[str] = Field(default_factory=list)
    tools_used: list[ToolUse] = Field(default_factory=list)


class DebateResult(BaseModel):

    judge: JudgeResult | None = None
    reflection: ReflectionResult | None = None
    fingerprint: ReasoningFingerprint | None = None
    memories_updated: int | None = None


class DebateDetail(DebateSummary):

    plan: DebatePlan | None
    rounds: list[RoundOut]
    result: DebateResult | None
    # True when POST /turns is allowed right now.
    can_submit_turn: bool
    # True when POST /finish is allowed right now.
    can_finish: bool
