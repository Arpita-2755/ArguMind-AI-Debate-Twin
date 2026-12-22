"""
The user's reasoning profile (Debate DNA) and how it changes over time.

The profile costs one LLM call, so it is rebuilt at the end of each
completed debate and cached on the user; reading it is free. History
comes straight from stored debates, with no LLM call.
"""

import traceback

from sqlalchemy import select

from app.debate_status import DebateStatus
from app.state_codec import decode_state
from db.database import SessionLocal
from db.models.debate import DebateModel
from db.repositories.user_repository import UserRepository
from schemas.reasoning_profile import UserReasoningProfile
from services.reasoning_profile_service import ReasoningProfileService


# Recent debates only: keeps the prompt bounded and the profile current.
MAX_FINGERPRINTS = 20


def completed_debates(user_id: str) -> list[DebateModel]:
    """Oldest first."""

    with SessionLocal() as session:

        debates = session.scalars(
            select(DebateModel)
            .where(
                DebateModel.user_id == user_id,
                DebateModel.status == DebateStatus.COMPLETED.value,
            )
            .order_by(DebateModel.created_at)
        ).all()

        for debate in debates:
            session.expunge(debate)

        return list(debates)


def history(user_id: str) -> list[dict]:

    points = []

    for debate in completed_debates(user_id):

        state = decode_state(debate.state_json)
        fingerprint = state.metadata.get("reasoning_fingerprint")
        judge = state.judge_result

        points.append({
            "debate_id": debate.id,
            "topic": debate.topic,
            "date": debate.created_at,
            "rounds": len(state.debate_history),
            "winner": debate.winner,
            "reasoning_score": (
                fingerprint.overall_reasoning_score if fingerprint else None
            ),
            "logic_score": judge.logic_score if judge else None,
            "evidence_score": judge.evidence_score if judge else None,
            "clarity_score": judge.clarity_score if judge else None,
            "persuasion_score": judge.persuasion_score if judge else None,
        })

    return points


def rebuild_profile(user_id: str) -> UserReasoningProfile | None:
    """Rebuild from recent fingerprints. Never raises: it's an extra."""

    try:
        debates = completed_debates(user_id)

        fingerprints = [
            fingerprint
            for fingerprint in (
                decode_state(debate.state_json).metadata.get("reasoning_fingerprint")
                for debate in debates
            )
            if fingerprint is not None
        ]

        if not fingerprints:
            return None

        profile = ReasoningProfileService.build_profile(
            fingerprints[-MAX_FINGERPRINTS:]
        )

        # The LLM's count isn't trusted; we know how many we analysed.
        profile.debates_analyzed = len(fingerprints)

        UserRepository.save_profile(
            user_id,
            profile.model_dump_json(),
            len(debates),
        )

        return profile

    except Exception:
        traceback.print_exc()
        return None


def cached_profile(user) -> UserReasoningProfile | None:

    if not user.profile_json:
        return None

    return UserReasoningProfile.model_validate_json(user.profile_json)
