from datetime import datetime

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app import profile_service
from app.deps import CurrentUser
from db.repositories.reasoning_memory_repository import ReasoningMemoryRepository
from schemas.reasoning_memory import MemoryStatus, MemoryType, ReasoningMemory
from schemas.reasoning_profile import UserReasoningProfile


router = APIRouter(prefix="/profile", tags=["profile"])


class HistoryPoint(BaseModel):

    debate_id: str
    topic: str
    date: datetime
    rounds: int
    winner: str | None
    reasoning_score: float | None
    logic_score: float | None
    evidence_score: float | None
    clarity_score: float | None
    persuasion_score: float | None


class ProfileOut(BaseModel):

    debates_completed: int
    # Null until the first debate is completed and analysed.
    profile: UserReasoningProfile | None
    # Debates completed since the profile was last rebuilt (normally 0).
    debates_since_profile: int
    history: list[HistoryPoint]


class MemoriesOut(BaseModel):

    items: list[ReasoningMemory]
    total: int


@router.get("", response_model=ProfileOut)
def get_profile(user: CurrentUser) -> ProfileOut:
    """Your reasoning profile and score history. No LLM call."""

    points = profile_service.history(user.id)

    return ProfileOut(
        debates_completed=len(points),
        profile=profile_service.cached_profile(user),
        debates_since_profile=max(0, len(points) - user.profile_debate_count),
        history=points,
    )


@router.get("/memories", response_model=MemoriesOut)
def get_memories(
    user: CurrentUser,
    memory_type: MemoryType | None = Query(None, alias="type"),
    include_deprecated: bool = False,
) -> MemoriesOut:
    """What ArguMind remembers about how you reason, most confident first."""

    memories = (
        ReasoningMemoryRepository.get_by_user(user.id)
        if include_deprecated
        else ReasoningMemoryRepository.get_active_by_user(user.id)
    )

    if memory_type is not None:
        memories = [m for m in memories if m.memory_type == memory_type]

    memories.sort(key=lambda m: (m.status != MemoryStatus.ACTIVE, -m.confidence))

    return MemoriesOut(items=memories, total=len(memories))
