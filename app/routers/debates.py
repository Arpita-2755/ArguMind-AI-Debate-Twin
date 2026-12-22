import json
import time
from datetime import timedelta
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse

from app import jobs
from app.debate_status import RUNNING_STATUSES, DebateStatus
from app.debate_views import can_finish, detail, summary
from app.deps import CurrentUser
from app.schemas.debates import (
    CreateDebateRequest,
    DebateDetail,
    DebateList,
    Side,
    TurnRequest,
)
from app.settings import MAX_DEBATES_PER_DAY
from app.state_codec import decode_state, encode_state
from db.repositories.debate_repository import DebateRepository
from graph.enums import DebatePhase
from graph.state import DebateState


router = APIRouter(prefix="/debates", tags=["debates"])

STANCES = {Side.FOR: ("Support", "Oppose"), Side.AGAINST: ("Oppose", "Support")}

# Server-sent events: poll interval, keep-alive, and maximum stream life.
EVENT_POLL_SECONDS = 1.0
EVENT_KEEPALIVE_SECONDS = 15.0
EVENT_MAX_SECONDS = 15 * 60


def _get_owned(debate_id: str, user):

    debate = DebateRepository.get_for_user(debate_id, user.id)

    if debate is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Debate not found.")

    return debate


def _conflict(debate, action: str) -> HTTPException:

    return HTTPException(
        status.HTTP_409_CONFLICT,
        f"Can't {action} while the debate is '{debate.status}'.",
    )


@router.post("", response_model=DebateDetail, status_code=status.HTTP_202_ACCEPTED)
def create_debate(body: CreateDebateRequest, user: CurrentUser) -> DebateDetail:
    """
    Start a debate. Planning runs in the background: follow
    GET /debates/{id}/events (or poll GET /debates/{id}) until the status
    is `awaiting_argument`.
    """

    if DebateRepository.count_created_since(user.id, timedelta(days=1)) >= MAX_DEBATES_PER_DAY:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Daily limit of {MAX_DEBATES_PER_DAY} debates reached.",
        )

    user_stance, ai_stance = STANCES[body.side]
    topic = " ".join(body.topic.split())

    state = DebateState(
        topic=topic,
        user_stance=user_stance,
        ai_stance=ai_stance,
        current_phase=DebatePhase.OPENING,
    )

    debate_id = str(uuid4())

    state.metadata.update({
        "user_id": user.id,
        # The memory agent records which debate taught each memory.
        "debate_id": debate_id,
        "fact_check_enabled": body.options.fact_check,
        "opponent_tools_enabled": body.options.opponent_tools,
        "web_search_enabled": body.options.web_search,
        "wikipedia_enabled": body.options.wikipedia,
    })

    debate = DebateRepository.create(
        user_id=user.id,
        topic=topic,
        user_stance=user_stance,
        ai_stance=ai_stance,
        total_rounds=body.rounds,
        state_json=encode_state(state),
        debate_id=debate_id,
    )

    jobs.submit_prepare(debate.id, body.rounds)

    return detail(debate)


@router.get("", response_model=DebateList)
def list_debates(
    user: CurrentUser,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> DebateList:

    debates, total = DebateRepository.list_for_user(user.id, limit, offset)

    return DebateList(
        items=[summary(debate) for debate in debates],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{debate_id}", response_model=DebateDetail)
def get_debate(debate_id: str, user: CurrentUser) -> DebateDetail:
    return detail(_get_owned(debate_id, user))


@router.post(
    "/{debate_id}/turns",
    response_model=DebateDetail,
    status_code=status.HTTP_202_ACCEPTED,
)
def submit_turn(debate_id: str, body: TurnRequest, user: CurrentUser) -> DebateDetail:
    """
    Send your argument for the current round. The fact check, evidence
    and the Opponent's reply run in the background. After the last round
    the debate is judged automatically.
    """

    debate = _get_owned(debate_id, user)

    argument = body.argument.strip()

    if not argument:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Argument is empty.")

    claimed = DebateRepository.claim(
        debate.id,
        from_statuses={DebateStatus.AWAITING_ARGUMENT},
        to_status=DebateStatus.PROCESSING_TURN,
        stage="Queued",
    )

    if not claimed:
        raise _conflict(DebateRepository.get(debate.id), "submit a turn")

    jobs.submit_turn(debate.id, argument)

    return detail(DebateRepository.get(debate.id))


@router.post(
    "/{debate_id}/finish",
    response_model=DebateDetail,
    status_code=status.HTTP_202_ACCEPTED,
)
def finish_debate(debate_id: str, user: CurrentUser) -> DebateDetail:
    """
    End the debate before its last round (at least one round played),
    or retry judging after `finish_failed`.
    """

    debate = _get_owned(debate_id, user)

    completed_turns = len(decode_state(debate.state_json).debate_history)

    if not can_finish(debate, completed_turns):
        raise _conflict(debate, "finish")

    claimed = DebateRepository.claim(
        debate.id,
        from_statuses={DebateStatus.AWAITING_ARGUMENT, DebateStatus.FINISH_FAILED},
        to_status=DebateStatus.FINISHING,
        stage="Queued",
    )

    if not claimed:
        raise _conflict(DebateRepository.get(debate.id), "finish")

    jobs.submit_finish(debate.id)

    return detail(DebateRepository.get(debate.id))


@router.delete("/{debate_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_debate(debate_id: str, user: CurrentUser) -> Response:
    """Delete a debate. Memories it already taught ArguMind are kept."""

    debate = _get_owned(debate_id, user)

    if DebateStatus(debate.status) in RUNNING_STATUSES:
        raise _conflict(debate, "delete")

    DebateRepository.delete(debate.id)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _event(name: str, data: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(data, default=str)}\n\n"


@router.get("/{debate_id}/events")
def debate_events(debate_id: str, user: CurrentUser) -> StreamingResponse:
    """
    Server-sent events while a job runs: a `progress` event on every
    status or stage change, then one `done` event when nothing is running.
    Needs the Authorization header, so in a browser use a fetch-based SSE
    client rather than EventSource.
    """

    _get_owned(debate_id, user)

    def stream():

        started = last_sent = time.monotonic()
        last_seen = None

        while True:

            debate = DebateRepository.get(debate_id)

            if debate is None:
                yield _event("done", {"status": "deleted"})
                return

            snapshot = summary(debate).model_dump(mode="json")
            key = (snapshot["status"], snapshot["stage"], snapshot["error"])

            if key != last_seen:
                last_seen = key
                last_sent = time.monotonic()
                yield _event("progress", snapshot)

            if DebateStatus(debate.status) not in RUNNING_STATUSES:
                yield _event("done", snapshot)
                return

            if time.monotonic() - started > EVENT_MAX_SECONDS:
                yield _event("timeout", snapshot)
                return

            if time.monotonic() - last_sent > EVENT_KEEPALIVE_SECONDS:
                last_sent = time.monotonic()
                yield ": keep-alive\n\n"

            time.sleep(EVENT_POLL_SECONDS)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
