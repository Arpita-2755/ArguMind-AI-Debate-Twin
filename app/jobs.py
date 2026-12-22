"""
Background debate jobs.

In-process threads, with progress and results in PostgreSQL: no Redis or
queue to run. The cost is that this assumes ONE server process; jobs
running when it stops are recovered at start-up (see
DebateRepository.recover_interrupted), not resumed.

Every job: the caller has already claimed the debate (atomic status
change), the job loads the saved state, runs one step, and saves. A
failed turn leaves the saved state untouched, so the user can resend.
"""

import traceback
from concurrent.futures import Future, ThreadPoolExecutor

from app import debate_runner, profile_service
from app.debate_status import DebateStatus
from app.settings import DEBATE_WORKERS
from app.state_codec import decode_state, encode_state
from db.repositories.debate_repository import DebateRepository


_executor = ThreadPoolExecutor(
    max_workers=DEBATE_WORKERS,
    thread_name_prefix="debate-job",
)


def _user_message(error: Exception) -> str:

    text = str(error)

    if "All LLM providers failed" in text:
        return (
            "All AI providers are busy or out of free quota right now. "
            "Please try again in a minute."
        )

    return f"Something went wrong: {type(error).__name__}."


def _progress(debate_id: str):
    return lambda stage: DebateRepository.set_stage(debate_id, stage)


def _prepare_job(debate_id: str, rounds: int) -> None:

    debate = DebateRepository.get(debate_id)

    try:
        state = debate_runner.prepare(
            decode_state(debate.state_json),
            rounds,
            _progress(debate_id),
        )
    except Exception as error:
        traceback.print_exc()
        DebateRepository.save(
            debate_id,
            DebateStatus.FAILED,
            error=_user_message(error),
        )
        return

    DebateRepository.save(
        debate_id,
        DebateStatus.AWAITING_ARGUMENT,
        state_json=encode_state(state),
        current_round=state.current_round,
        total_rounds=state.debate_plan.rounds,
    )


def _turn_job(debate_id: str, user_argument: str) -> None:

    debate = DebateRepository.get(debate_id)

    try:
        state = debate_runner.play_turn(
            decode_state(debate.state_json),
            user_argument,
            _progress(debate_id),
        )
    except Exception as error:
        traceback.print_exc()
        # Saved state is unchanged: the turn simply didn't happen.
        DebateRepository.save(
            debate_id,
            DebateStatus.AWAITING_ARGUMENT,
            error=_user_message(error),
        )
        return

    final = len(state.debate_history) >= state.debate_plan.rounds

    DebateRepository.save(
        debate_id,
        DebateStatus.FINISHING if final else DebateStatus.AWAITING_ARGUMENT,
        state_json=encode_state(state),
        current_round=state.current_round,
    )

    if final:
        DebateRepository.set_stage(debate_id, "Queued")
        _finish_job(debate_id)


def _finish_job(debate_id: str) -> None:

    debate = DebateRepository.get(debate_id)

    try:
        state = debate_runner.finish(
            decode_state(debate.state_json),
            _progress(debate_id),
        )
    except Exception as error:
        traceback.print_exc()
        DebateRepository.save(
            debate_id,
            DebateStatus.FINISH_FAILED,
            error=_user_message(error),
        )
        return

    # Saved as completed first: the profile is built from completed
    # debates, and a profile failure must not undo the debate.
    DebateRepository.save(
        debate_id,
        DebateStatus.COMPLETED,
        state_json=encode_state(state),
        winner=state.judge_result.winner if state.judge_result else None,
    )

    profile_service.rebuild_profile(debate.user_id)


def submit_prepare(debate_id: str, rounds: int) -> Future:
    return _executor.submit(_prepare_job, debate_id, rounds)


def submit_turn(debate_id: str, user_argument: str) -> Future:
    return _executor.submit(_turn_job, debate_id, user_argument)


def submit_finish(debate_id: str) -> Future:
    return _executor.submit(_finish_job, debate_id)
