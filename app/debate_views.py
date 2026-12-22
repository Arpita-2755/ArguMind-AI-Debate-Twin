"""Turn stored debates into API responses."""

from app.debate_status import DebateStatus
from app.schemas.debates import (
    DebateDetail,
    DebateResult,
    DebateSummary,
    RoundOut,
    ToolUse,
)
from app.state_codec import decode_state
from db.models.debate import DebateModel


PREVIEW_CHARS = 300


def summary(debate: DebateModel) -> DebateSummary:

    return DebateSummary(
        id=debate.id,
        topic=debate.topic,
        user_stance=debate.user_stance,
        ai_stance=debate.ai_stance,
        status=DebateStatus(debate.status),
        stage=debate.stage,
        error=debate.error,
        current_round=debate.current_round,
        total_rounds=debate.total_rounds,
        winner=debate.winner,
        created_at=debate.created_at,
        updated_at=debate.updated_at,
    )


def can_finish(debate: DebateModel, completed_turns: int) -> bool:

    status = DebateStatus(debate.status)

    if status == DebateStatus.FINISH_FAILED:
        return True

    return status == DebateStatus.AWAITING_ARGUMENT and completed_turns > 0


def detail(debate: DebateModel) -> DebateDetail:

    state = decode_state(debate.state_json)

    fact_checks = state.metadata.get("fact_checks", {})
    evidence_log = state.metadata.get("evidence_log", {})

    rounds = []

    for turn in state.debate_history:

        tools = [
            ToolUse(
                agent=output.agent,
                tool_name=output.tool_name,
                arguments=output.arguments,
                ok=output.ok,
                duration_ms=output.duration_ms,
                result_preview=output.result[:PREVIEW_CHARS],
            )
            for output in state.tool_outputs
            if output.round_number == turn.round_number
        ]

        rounds.append(
            RoundOut(
                round_number=turn.round_number,
                phase=turn.phase,
                user_argument=turn.user_argument,
                opponent_argument=turn.opponent_argument,
                fact_check=fact_checks.get(turn.round_number),
                evidence_sources=evidence_log.get(turn.round_number, []),
                tools_used=tools,
            )
        )

    result = None

    if state.judge_result is not None:
        result = DebateResult(
            judge=state.judge_result,
            reflection=state.metadata.get("reflection"),
            fingerprint=state.metadata.get("reasoning_fingerprint"),
            memories_updated=state.metadata.get("stored_memory_count"),
        )

    return DebateDetail(
        **summary(debate).model_dump(),
        plan=state.debate_plan,
        rounds=rounds,
        result=result,
        can_submit_turn=DebateStatus(debate.status) == DebateStatus.AWAITING_ARGUMENT,
        can_finish=can_finish(debate, len(state.debate_history)),
    )
