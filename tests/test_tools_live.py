"""
LIVE tool-calling check: one real round with the Fact-Checker and the
Opponent using real tools (DuckDuckGo, Wikipedia, evidence library,
calculator) through the real LLM router. About 4-8 LLM requests.

Run: python -m tests.test_tools_live
"""

from uuid import uuid4

from db.repositories.evidence_chunk_repository import EvidenceChunkRepository
from graph.builder import evidence_graph, fact_check_graph, opponent_graph
from graph.enums import DebatePhase
from graph.state import DebateState
from schemas.debate_plan import DebatePlan
from services.debate_service import DebateService


TOPIC = "Should AI replace software engineers?"

# Contains a checkable, inflated statistic on purpose.
USER_ARGUMENT = (
    "GitHub reported that Copilot writes 95 percent of the code in files "
    "where it is enabled, and software developer jobs in the US have "
    "already fallen by half since 2022. Engineers are being replaced."
)

collection = f"tools-live-{uuid4()}"

state = DebateState(
    topic=TOPIC,
    user_stance="Support",
    ai_stance="Oppose",
    current_phase=DebatePhase.REBUTTAL,
)

state.debate_plan = DebatePlan(
    topic=TOPIC,
    category="Technology",
    difficulty="Intermediate",
    strategy="Evidence Driven",
    ai_position="Oppose",
    rounds=3,
    opening_speaker="User",
)

state.metadata["user_id"] = f"tools-live-{uuid4()}"
state.metadata["evidence_collection"] = collection

print("=" * 50)
print("     LIVE TOOLS TEST")
print("=" * 50)

try:
    state = DebateService.start_turn(state, USER_ARGUMENT)

    print("\n[1/3] Fact-Checker ...")
    state = DebateState(**fact_check_graph.invoke(state))

    report = state.metadata.get("fact_checks", {}).get(1)

    assert report is not None, "Fact check produced no report"

    for check in report.checks:
        print(f"\n  {check.verdict.value.upper()}: {check.claim}")
        print(f"    {check.explanation}")
        print(f"    sources: {check.sources}")

    print("\n[2/3] Evidence ...")
    state = DebateState(**evidence_graph.invoke(state))
    print(f"  {len(state.retrieved_evidence)} evidence chunks")

    print("\n[3/3] Opponent with tools ...")
    state = DebateState(**opponent_graph.invoke(state))

    print("\n---------- TOOLS USED ----------")

    for output in state.tool_outputs:
        print(
            f"  {output.agent}: {output.tool_name}({output.arguments}) "
            f"{'ok' if output.ok else 'FAILED'} {output.duration_ms} ms"
        )

    reply = state.debate_history[-1].opponent_argument

    print("\n---------- OPPONENT ----------\n")
    print(reply)
    print(f"\n({len(reply.split())} words)")

    assert reply.strip()
    assert any(o.agent == "FactChecker" for o in state.tool_outputs), (
        "The Fact-Checker never called a tool"
    )

finally:
    EvidenceChunkRepository.delete_collection(collection)

print("\n" + "=" * 50)
print("✅ LIVE TOOLS TEST FINISHED (read verdicts and reply for quality)")
print("=" * 50)
