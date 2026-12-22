"""
Debate API end to end: create -> turns -> judged, with background jobs,
progress events, failures, ownership and limits.

Fake LLM (answers every agent), fake embedder, no web/Wikipedia; real
FastAPI app, worker threads and PostgreSQL. Test users, their debates
and memories are deleted at the end.
Run: python -m tests.test_api_debates
"""

import json
import threading
import time
from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

import app.routers.debates as debates_router
from app.debate_status import DebateStatus
from app.main import app
from app.state_codec import decode_state, encode_state
from db.database import SessionLocal
from db.models.debate import DebateModel
from db.models.reasoning_memory import ReasoningMemoryModel
from db.models.user import UserModel
from db.repositories.debate_repository import DebateRepository
from graph.enums import DebatePhase
from graph.state import DebateState
from schemas.debate_plan import DebatePlan
from schemas.fact_check import ClaimCheck, FactCheckReport, Verdict
from schemas.judge_result import JudgeResult
from schemas.reasoning_fingerprint import ReasoningFingerprint
from schemas.reasoning_profile import UserReasoningProfile
from schemas.reflection import ReflectionResult
from schemas.tool_calling import ToolResponse, ToolResult
from services.embedding_service import EmbeddingService
from services.llm_service import LLMService
from services.providers.base import BaseLLMProvider
from tests.api_helpers import TEST_EMAIL_DOMAIN, auth_header, delete_test_users, register
from tests.fake_embedder import HashingEmbedder


# ========================================
# Fake LLM for every agent
# ========================================

class FakeDebateProvider(BaseLLMProvider):

    def __init__(self):
        self.opponent_calls = 0
        # Cleared to hold the Opponent mid-turn.
        self.gate = threading.Event()
        self.gate.set()
        self.fail_opponent = False
        self.fail_profile = False
        self.profile_attempts = 0

    def generate(self, prompt):
        # A real outage takes down the Opponent's plain fallback too.
        if self.fail_opponent:
            raise RuntimeError("All LLM providers failed.\nFake: down")
        return "Plain reply."

    def generate_structured(self, prompt, schema):

        if schema is DebatePlan:
            return DebatePlan(
                topic="t", category="Technology", difficulty="Intermediate",
                strategy="Evidence Driven", ai_position="Oppose", rounds=5,
                opening_speaker="User",
            )

        if schema is JudgeResult:
            return JudgeResult(
                winner="Opponent", logic_score=7, evidence_score=6,
                clarity_score=8, persuasion_score=7, strengths=["clear"],
                weaknesses=["thin evidence"], summary="Close debate.",
            )

        if schema is ReflectionResult:
            return ReflectionResult(
                reasoning_patterns=["causal reasoning"], strengths=["structure"],
                weaknesses=["few sources"], assumptions=["automation is linear"],
                fallacies=[], evidence_usage="light", overall_reasoning_quality=6.5,
                summary="Solid but under-evidenced.",
            )

        if schema is ReasoningFingerprint:
            return ReasoningFingerprint(
                reasoning_style=["analytical"],
                strongest_reasoning_patterns=["causal reasoning"],
                weakest_reasoning_patterns=["empirical support"],
                evidence_style="anecdotal", argument_style=["direct"],
                common_assumptions=["automation is linear"],
                fallacy_tendencies=["hasty generalisation"],
                reasoning_strengths=["clear structure"],
                reasoning_weaknesses=["rarely cites data"],
                overall_reasoning_score=6.5, profile_summary="Analytical.",
            )

        if schema is UserReasoningProfile:
            self.profile_attempts += 1
            if self.fail_profile:
                raise RuntimeError("All LLM providers failed.\nFake: profile down")
            return UserReasoningProfile(
                reasoning_style=["analytical"],
                strongest_reasoning_patterns=["causal reasoning"],
                weakest_reasoning_patterns=["empirical support"],
                evidence_style="anecdotal", argument_style=["direct"],
                common_assumptions=["automation is linear"],
                fallacy_tendencies=["hasty generalisation"],
                reasoning_strengths=["clear structure"],
                reasoning_weaknesses=["rarely cites data"],
                overall_reasoning_score=6.5,
                debates_analyzed=99,  # wrong on purpose: the API corrects it
                profile_summary="An analytical debater who under-uses data.",
            )

        raise AssertionError(f"Unexpected schema {schema.__name__}")

    def generate_with_tools(self, messages, tools):

        system = messages[0].content or ""

        if "You are a rigorous, neutral fact-checker" in system:
            return ToolResponse(content=json.dumps({
                "checks": [{
                    "claim": "AI writes most code", "verdict": "unverified",
                    "explanation": "No source found.", "sources": [],
                }],
                "summary": "One claim checked.",
            }))

        self.gate.wait(timeout=10)

        if self.fail_opponent:
            raise RuntimeError("All LLM providers failed.\nFake: down")

        self.opponent_calls += 1
        return ToolResponse(content=f"Opponent reply {self.opponent_calls}.")


provider = FakeDebateProvider()

OPTIONS = {"fact_check": True, "opponent_tools": True, "web_search": False, "wikipedia": False}


# ========================================
# Helpers
# ========================================

def create(client, headers, rounds=2, topic="Should AI replace software engineers?"):

    response = client.post(
        "/api/v1/debates",
        json={"topic": topic, "side": "for", "rounds": rounds, "options": OPTIONS},
        headers=headers,
    )

    assert response.status_code == 202, response.text

    return response.json()


def wait_idle(client, headers, debate_id, timeout=20):

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:

        body = client.get(f"/api/v1/debates/{debate_id}", headers=headers).json()

        if body["status"] not in ("preparing", "processing_turn", "finishing"):
            return body

        time.sleep(0.05)

    raise AssertionError(f"Debate {debate_id} still running: {body['status']}")


def turn(client, headers, debate_id, argument="AI writes most code already."):
    return client.post(
        f"/api/v1/debates/{debate_id}/turns",
        json={"argument": argument},
        headers=headers,
    )


def read_events(client, headers, debate_id):

    events = []

    with client.stream("GET", f"/api/v1/debates/{debate_id}/events", headers=headers) as response:

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")

        name = None

        for line in response.iter_lines():

            if line.startswith("event: "):
                name = line[len("event: "):]

            elif line.startswith("data: "):
                events.append((name, json.loads(line[len("data: "):])))

    return events


def delete_test_memories():

    with SessionLocal() as session:

        test_ids = select(UserModel.id).where(
            UserModel.email.like(f"%@{TEST_EMAIL_DOMAIN}")
        )

        session.execute(
            delete(ReasoningMemoryModel).where(ReasoningMemoryModel.user_id.in_(test_ids))
        )

        session.commit()


# ========================================
# Tests
# ========================================

def test_state_codec_round_trip():

    state = DebateState(
        topic="t", user_stance="Support", ai_stance="Oppose",
        current_phase=DebatePhase.REBUTTAL, current_round=2,
    )

    state.debate_plan = provider.generate_structured("", DebatePlan)
    state.tool_outputs.append(ToolResult(
        tool_call_id="1", tool_name="calculator", result="2", ok=True,
        agent="Opponent", round_number=1,
    ))
    state.judge_result = provider.generate_structured("", JudgeResult)
    state.metadata.update({
        "user_id": "u", "wikipedia_fetched": True,
        "fact_checks": {1: FactCheckReport(checks=[ClaimCheck(
            claim="c", verdict=Verdict.MISLEADING, explanation="e")])},
        "evidence_log": {1: ["a.md"], 2: []},
        "reflection": provider.generate_structured("", ReflectionResult),
        "reasoning_fingerprint": provider.generate_structured("", ReasoningFingerprint),
    })

    encoded = encode_state(state)
    decoded = decode_state(json.loads(json.dumps(encoded)))

    assert decoded.current_phase == DebatePhase.REBUTTAL
    assert decoded.debate_plan == state.debate_plan
    assert decoded.tool_outputs == state.tool_outputs
    assert decoded.judge_result == state.judge_result
    assert decoded.metadata["fact_checks"][1].checks[0].verdict == Verdict.MISLEADING
    assert decoded.metadata["evidence_log"] == {1: ["a.md"], 2: []}
    assert decoded.metadata["reflection"] == state.metadata["reflection"]
    assert encode_state(decoded) == encoded

    state.metadata["mystery"] = object()

    try:
        encode_state(state)
    except TypeError as error:
        assert "mystery" in str(error)
    else:
        raise AssertionError("Unknown metadata objects must not be dropped silently")


def test_full_debate(client):

    owner = auth_header(register(client))

    created = create(client, owner, rounds=2)

    assert created["status"] == "preparing"
    assert created["user_stance"] == "Support" and created["ai_stance"] == "Oppose"
    assert created["can_submit_turn"] is False

    debate_id = created["id"]
    ready = wait_idle(client, owner, debate_id)

    assert ready["status"] == "awaiting_argument", ready
    assert ready["plan"]["rounds"] == 2, "The user's round count wins over the Moderator's"
    assert ready["can_submit_turn"] and not ready["can_finish"]

    # Round 1, held at the Opponent so the race is deterministic.
    provider.gate.clear()

    accepted = turn(client, owner, debate_id)
    assert accepted.status_code == 202
    assert accepted.json()["status"] == "processing_turn"

    duplicate = turn(client, owner, debate_id, "double click")
    assert duplicate.status_code == 409

    provider.gate.set()

    after_one = wait_idle(client, owner, debate_id)

    assert after_one["status"] == "awaiting_argument"
    assert after_one["current_round"] == 2
    assert after_one["can_finish"] is True

    first = after_one["rounds"][0]
    assert first["user_argument"] == "AI writes most code already."
    assert first["opponent_argument"].startswith("Opponent reply")
    assert first["phase"] == "opening"
    assert first["fact_check"]["checks"][0]["verdict"] == "unverified"

    # Round 2 is the last: the debate is judged automatically.
    assert turn(client, owner, debate_id, "Final argument.").status_code == 202

    events = read_events(client, owner, debate_id)

    # The fake LLM is fast, so the 1 s poll may skip stages; the stream
    # must still report only real statuses and end with "done".
    statuses = {data["status"] for name, data in events}
    assert statuses <= {"processing_turn", "finishing", "completed"}, statuses
    assert [name for name, _ in events].count("done") == 1
    assert events[-1][0] == "done"
    assert events[-1][1]["status"] == "completed"
    assert events[-1][1]["stage"] is None

    done = client.get(f"/api/v1/debates/{debate_id}", headers=owner).json()

    assert done["status"] == "completed"
    assert done["winner"] == "Opponent"
    assert [r["phase"] for r in done["rounds"]] == ["opening", "closing"]
    assert done["result"]["judge"]["summary"] == "Close debate."
    assert done["result"]["fingerprint"]["reasoning_weaknesses"] == ["rarely cites data"]
    assert done["result"]["memories_updated"] > 0
    assert not done["can_submit_turn"] and not done["can_finish"]

    assert turn(client, owner, debate_id).status_code == 409

    # Listing
    listing = client.get("/api/v1/debates", headers=owner).json()
    assert listing["total"] == 1
    assert listing["items"][0]["id"] == debate_id

    return owner, debate_id


def test_ownership_and_auth(client, debate_id):

    stranger = auth_header(register(client))

    for method, path in (
        ("GET", f"/api/v1/debates/{debate_id}"),
        ("POST", f"/api/v1/debates/{debate_id}/finish"),
        ("DELETE", f"/api/v1/debates/{debate_id}"),
        ("GET", f"/api/v1/debates/{debate_id}/events"),
    ):
        assert client.request(method, path, headers=stranger).status_code == 404, path

    assert turn(client, stranger, debate_id).status_code == 404
    assert client.get("/api/v1/debates", headers=stranger).json()["total"] == 0
    assert client.get(f"/api/v1/debates/{debate_id}").status_code == 401
    assert client.get("/api/v1/debates/does-not-exist", headers=stranger).status_code == 404


def test_failed_turn_can_be_resent(client):

    owner = auth_header(register(client))
    debate_id = create(client, owner, rounds=3)["id"]
    wait_idle(client, owner, debate_id)

    provider.fail_opponent = True

    try:
        assert turn(client, owner, debate_id).status_code == 202
        failed = wait_idle(client, owner, debate_id)
    finally:
        provider.fail_opponent = False

    assert failed["status"] == "awaiting_argument"
    assert "busy or out of free quota" in failed["error"]
    assert failed["rounds"] == [], "A failed turn must not be half-saved"
    assert failed["current_round"] == 1

    assert turn(client, owner, debate_id).status_code == 202
    resent = wait_idle(client, owner, debate_id)

    assert resent["error"] is None
    assert len(resent["rounds"]) == 1

    return owner, debate_id


def test_finish_early_and_delete(client, owner, debate_id):

    early = client.post(f"/api/v1/debates/{debate_id}/finish", headers=owner)
    assert early.status_code == 202

    done = wait_idle(client, owner, debate_id)
    assert done["status"] == "completed"
    assert len(done["rounds"]) == 1

    # A fresh debate with no rounds can't be finished.
    fresh = create(client, owner, rounds=2)["id"]
    wait_idle(client, owner, fresh)
    assert client.post(f"/api/v1/debates/{fresh}/finish", headers=owner).status_code == 409

    # Can't delete while a job runs.
    provider.gate.clear()
    try:
        assert turn(client, owner, fresh).status_code == 202
        assert client.delete(f"/api/v1/debates/{fresh}", headers=owner).status_code == 409
    finally:
        provider.gate.set()

    wait_idle(client, owner, fresh)

    assert client.delete(f"/api/v1/debates/{fresh}", headers=owner).status_code == 204
    assert client.get(f"/api/v1/debates/{fresh}", headers=owner).status_code == 404


def test_validation_and_daily_limit(client):

    owner = auth_header(register(client))

    for bad in (
        {"topic": "Is AI good?", "side": "for", "rounds": 6},
        {"topic": "Is AI good?", "side": "for", "rounds": 0},
        {"topic": "Hi", "side": "for"},
        {"topic": "Is AI good?", "side": "maybe"},
    ):
        assert client.post("/api/v1/debates", json=bad, headers=owner).status_code == 422, bad

    debate_id = create(client, owner)["id"]
    wait_idle(client, owner, debate_id)

    assert turn(client, owner, debate_id, "x" * 3001).status_code == 422
    assert turn(client, owner, debate_id, "   ").status_code == 422

    original = debates_router.MAX_DEBATES_PER_DAY
    debates_router.MAX_DEBATES_PER_DAY = 1

    try:
        limited = client.post(
            "/api/v1/debates",
            json={"topic": "Is AI good for us?", "side": "against"},
            headers=owner,
        )
        assert limited.status_code == 429
    finally:
        debates_router.MAX_DEBATES_PER_DAY = original


def wait_profile(client, headers, timeout=10):

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:

        body = client.get("/api/v1/profile", headers=headers).json()

        if body["debates_since_profile"] == 0:
            return body

        time.sleep(0.05)

    raise AssertionError(f"Profile never caught up: {body}")


def test_profile_and_memories(client, owner):

    profile = wait_profile(client, owner)

    assert profile["debates_completed"] == 1
    assert profile["profile"]["profile_summary"].startswith("An analytical")
    assert profile["profile"]["debates_analyzed"] == 1

    point = profile["history"][0]
    assert point["winner"] == "Opponent"
    assert point["reasoning_score"] == 6.5
    assert point["evidence_score"] == 6
    assert point["rounds"] == 2

    memories = client.get("/api/v1/profile/memories", headers=owner).json()
    assert memories["total"] > 0
    confidences = [m["confidence"] for m in memories["items"]]
    assert confidences == sorted(confidences, reverse=True)

    weaknesses = client.get(
        "/api/v1/profile/memories?type=weakness", headers=owner
    ).json()
    assert weaknesses["total"] >= 1
    assert all(m["memory_type"] == "weakness" for m in weaknesses["items"])
    assert any("rarely cites data" in m["content"].lower() for m in weaknesses["items"])

    assert client.get("/api/v1/profile/memories?type=nonsense", headers=owner).status_code == 422

    newcomer = auth_header(register(client))
    empty = client.get("/api/v1/profile", headers=newcomer).json()
    assert empty == {
        "debates_completed": 0, "profile": None,
        "debates_since_profile": 0, "history": [],
    }
    assert client.get("/api/v1/profile/memories", headers=newcomer).json()["total"] == 0
    assert client.get("/api/v1/profile").status_code == 401


def test_profile_failure_keeps_debate(client):

    owner = auth_header(register(client))
    debate_id = create(client, owner, rounds=1)["id"]
    wait_idle(client, owner, debate_id)

    provider.fail_profile = True
    attempts_before = provider.profile_attempts

    try:
        assert turn(client, owner, debate_id).status_code == 202
        done = wait_idle(client, owner, debate_id)

        # Wait until the failing rebuild has really run.
        deadline = time.monotonic() + 10
        while provider.profile_attempts == attempts_before:
            assert time.monotonic() < deadline, "Profile rebuild never ran"
            time.sleep(0.05)
        time.sleep(0.1)
    finally:
        provider.fail_profile = False

    assert done["status"] == "completed"

    profile = client.get("/api/v1/profile", headers=owner).json()
    assert profile["debates_completed"] == 1
    assert profile["profile"] is None
    assert profile["debates_since_profile"] == 1


def test_restart_recovery(client):

    owner = register(client)
    debate_id = create(client, auth_header(owner))["id"]
    wait_idle(client, auth_header(owner), debate_id)

    # Pretend the server died mid-turn.
    with SessionLocal() as session:
        session.get(DebateModel, debate_id).status = DebateStatus.PROCESSING_TURN.value
        session.commit()

    assert DebateRepository.recover_interrupted() >= 1

    recovered = DebateRepository.get(debate_id)
    assert recovered.status == DebateStatus.AWAITING_ARGUMENT.value
    assert "restarted" in recovered.error


if __name__ == "__main__":

    print("=" * 50)
    print("     DEBATE API TESTS")
    print("=" * 50)

    LLMService.set_provider(provider)
    EmbeddingService.set_embedder(HashingEmbedder())

    try:
        test_state_codec_round_trip()
        print("✅ State codec round trip; unknown metadata fails loudly")

        with TestClient(app) as client:

            owner, debate_id = test_full_debate(client)
            print("✅ Full debate: plan, turns, 409 on double submit, auto-judged, SSE")

            test_ownership_and_auth(client, debate_id)
            print("✅ Other users get 404; no token gets 401")

            test_profile_and_memories(client, owner)
            print("✅ Profile rebuilt after the debate; history and memories endpoints")

            test_profile_failure_keeps_debate(client)
            print("✅ A failed profile rebuild doesn't undo the debate")

            owner, debate_id = test_failed_turn_can_be_resent(client)
            print("✅ Failed turn: friendly error, nothing half-saved, resend works")

            test_finish_early_and_delete(client, owner, debate_id)
            print("✅ Finish early; 409 with no rounds; delete blocked while running")

            test_validation_and_daily_limit(client)
            print("✅ Validation and daily limit (429)")

            test_restart_recovery(client)
            print("✅ Debates interrupted by a restart are recovered")

    finally:
        provider.gate.set()
        delete_test_memories()
        delete_test_users()
        EmbeddingService.set_embedder(None)

    print("\n" + "=" * 50)
    print("✅ ALL DEBATE API TESTS PASSED")
    print("=" * 50)
