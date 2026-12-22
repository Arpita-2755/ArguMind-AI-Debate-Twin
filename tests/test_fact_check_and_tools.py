"""
Fact-Checker, Opponent with tools, and Judge with fact checks.

Scripted fake LLM, fake embedder, no web search; real PostgreSQL with
a uuid evidence collection that is deleted at the end. No API quota.
Run: python -m tests.test_fact_check_and_tools
"""

import json
from uuid import uuid4

from db.repositories.evidence_chunk_repository import EvidenceChunkRepository
from graph.builder import evidence_graph, fact_check_graph, opponent_graph
from graph.enums import DebatePhase
from graph.state import DebateState
from prompts.judge_prompt import build_judge_prompt
from prompts.opponent_prompt import TOOL_RULES
from schemas.debate_plan import DebatePlan
from schemas.debate_transcript import DebateTranscript
from schemas.evidence import SourceDocument, SourceType
from schemas.fact_check import ClaimCheck, FactCheckReport, Verdict
from schemas.tool_calling import ToolCall, ToolResponse, ToolResult
from services.debate_service import DebateService
from services.embedding_service import EmbeddingService
from services.evidence_ingestion_service import EvidenceIngestionService
from services.fact_check_service import FactCheckService
from services.llm_service import LLMService
from services.providers.base import BaseLLMProvider
from tests.fake_embedder import HashingEmbedder


class ScriptedProvider(BaseLLMProvider):

    def __init__(self, tool_steps=(), structured=(), plain="Plain reply."):
        self.tool_steps = list(tool_steps)
        self.structured = list(structured)
        self.plain = plain
        self.tool_prompts = []
        self.plain_prompts = []
        self.structured_prompts = []

    def generate(self, prompt):
        self.plain_prompts.append(prompt)
        return self.plain

    def generate_structured(self, prompt, schema):
        self.structured_prompts.append(prompt)
        return self.structured.pop(0)

    def generate_with_tools(self, messages, tools):
        self.tool_prompts.append((list(messages), [t.name for t in tools]))
        step = self.tool_steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


def tool_call(name, arguments, call_id="c1"):
    return ToolResponse(tool_calls=[ToolCall(id=call_id, name=name, arguments=arguments)])


def final(text):
    return ToolResponse(content=text)


EVIDENCE_TEXT = (
    "Jevons paradox: when software becomes cheaper to produce, demand "
    "for software engineers has historically risen, not fallen."
)

USER_ARGUMENT = (
    "Cheaper software production means demand for engineers will fall, "
    "and AI already writes 90 percent of all code."
)

plan = DebatePlan(
    topic="Should AI replace software engineers?",
    category="Technology",
    difficulty="Intermediate",
    strategy="Evidence Driven",
    ai_position="Oppose",
    rounds=3,
    opening_speaker="User",
)


def new_state(collection, **metadata):

    state = DebateState(
        topic=plan.topic,
        user_stance="Support",
        ai_stance="Oppose",
        current_phase=DebatePhase.REBUTTAL,
    )

    state.debate_plan = plan
    state.metadata.update({
        "user_id": f"tools-test-{uuid4()}",
        "evidence_collection": collection,
        "evidence_min_score": 0.2,
        "wikipedia_enabled": False,
        "web_search_enabled": False,
    })
    state.metadata.update(metadata)

    return DebateService.start_turn(state, USER_ARGUMENT)


def report_json(sources):

    return json.dumps({
        "checks": [
            {
                "claim": "Cheaper software reduces demand for engineers",
                "verdict": "contradicted",
                "explanation": "The evidence library says demand rose.",
                "sources": sources,
            },
            {
                "claim": "AI writes 90 percent of all code",
                "verdict": "supported",
                "explanation": "Invented without a source.",
                "sources": ["https://made-up.example"],
            },
        ],
        "summary": "One claim contradicted.",
    })


def run(graph, state):
    return DebateState(**graph.invoke(state))


# ========================================
# Grounding
# ========================================

def test_grounding_rules():

    report = FactCheckReport(checks=[
        ClaimCheck(claim="a", verdict=Verdict.SUPPORTED, explanation="x",
                   sources=["https://real.org/page", "https://fake.org"]),
        ClaimCheck(claim="b", verdict=Verdict.CONTRADICTED, explanation="y",
                   sources=["https://fake.org"]),
        ClaimCheck(claim="c", verdict=Verdict.UNVERIFIED, explanation="z"),
    ])

    results = [
        ToolResult(tool_call_id="1", tool_name="web_search",
                   result="[1] Real\nURL: https://real.org/page\ntext", ok=True),
        ToolResult(tool_call_id="2", tool_name="web_search",
                   result="Error: https://fake.org timed out", ok=False),
    ]

    grounded = FactCheckService.ground(report, results)

    assert grounded.checks[0].verdict == Verdict.SUPPORTED
    assert grounded.checks[0].sources == ["https://real.org/page"]

    # Its only source came from a failed call: downgraded.
    assert grounded.checks[1].verdict == Verdict.UNVERIFIED
    assert "unverified" in grounded.checks[1].explanation

    assert grounded.checks[2].verdict == Verdict.UNVERIFIED


# ========================================
# Fact-Checker agent
# ========================================

def test_fact_checker_uses_tools_and_is_grounded(collection):

    provider = ScriptedProvider(tool_steps=[
        tool_call("search_evidence", {"query": "cheaper software demand engineers"}),
        final(report_json(["jevons.md"])),
    ])

    LLMService.set_provider(provider)

    state = run(fact_check_graph, new_state(collection))

    report = state.metadata["fact_checks"][1]

    assert report.checks[0].verdict == Verdict.CONTRADICTED
    assert report.checks[0].sources == ["jevons.md"]
    # Unsupported "supported" verdict was downgraded.
    assert report.checks[1].verdict == Verdict.UNVERIFIED
    assert report.checks[1].sources == []

    assert [o.tool_name for o in state.tool_outputs] == ["search_evidence"]
    assert state.tool_outputs[0].agent == "FactChecker"
    assert state.tool_outputs[0].round_number == 1
    assert "Jevons paradox" in state.tool_outputs[0].result

    # The web search tool was turned off for this debate.
    assert "web_search" not in provider.tool_prompts[0][1]


def test_fact_checker_repairs_non_json_answer(collection):

    repaired = FactCheckReport(checks=[], summary="No checkable claims.")

    provider = ScriptedProvider(
        tool_steps=[final("I found no checkable claims, sorry!")],
        structured=[repaired],
    )

    LLMService.set_provider(provider)

    state = run(fact_check_graph, new_state(collection))

    assert state.metadata["fact_checks"][1].summary == "No checkable claims."
    assert "I found no checkable claims" in provider.structured_prompts[0]


def test_fact_checker_disabled_or_failing(collection):

    provider = ScriptedProvider(tool_steps=[RuntimeError("all providers down")])

    LLMService.set_provider(provider)

    state = run(fact_check_graph, new_state(collection, fact_check_enabled=False))
    assert "fact_checks" not in state.metadata
    assert provider.tool_prompts == []

    state = run(fact_check_graph, new_state(collection))
    assert "fact_checks" not in state.metadata


# ========================================
# Opponent with tools
# ========================================

def test_opponent_uses_tools_and_fact_check(collection):

    provider = ScriptedProvider(tool_steps=[
        # Fact-Checker
        tool_call("search_evidence", {"query": "cheaper software demand"}),
        final(report_json(["jevons.md"])),
        # Opponent
        tool_call("calculator", {"expression": "100 - 90"}, "op1"),
        final("Your 90 percent figure leaves 10 percent... (Source: jevons.md)"),
    ])

    LLMService.set_provider(provider)

    state = new_state(collection)
    state = run(fact_check_graph, state)
    state = run(evidence_graph, state)
    state = run(opponent_graph, state)

    assert state.debate_history[-1].opponent_argument.startswith("Your 90 percent")

    opponent_messages, opponent_tools = provider.tool_prompts[2]
    system = opponent_messages[0].content

    assert TOOL_RULES in system
    assert "FACT CHECK OF THE USER'S CURRENT ARGUMENT" in system
    assert "Verdict: CONTRADICTED" in system
    assert "RETRIEVED EVIDENCE" in system
    assert "calculator" in opponent_tools

    by_agent = [(o.agent, o.tool_name, o.result) for o in state.tool_outputs]
    assert by_agent[0][:2] == ("FactChecker", "search_evidence")
    assert by_agent[1] == ("Opponent", "calculator", "100 - 90 = 10")


def test_opponent_tool_failure_falls_back(collection):

    provider = ScriptedProvider(
        tool_steps=[RuntimeError("tool step exploded")],
        plain="Plain opponent reply.",
    )

    LLMService.set_provider(provider)

    state = run(opponent_graph, new_state(collection, fact_check_enabled=False))

    assert state.debate_history[-1].opponent_argument == "Plain opponent reply."
    # The fallback prompt uses the no-tools rules.
    assert TOOL_RULES not in provider.plain_prompts[-1]


# ========================================
# Judge sees fact checks
# ========================================

def test_judge_prompt_includes_fact_checks():

    state = new_state("unused")
    state.debate_history[-1].opponent_argument = "Reply."

    transcript = DebateTranscript(
        topic=plan.topic, debate_plan=plan, turns=state.debate_history
    )

    checks = {
        1: FactCheckReport(checks=[
            ClaimCheck(claim="AI writes 90% of code", verdict=Verdict.MISLEADING,
                       explanation="Stretched.", sources=["https://x.org"]),
        ])
    }

    prompt = build_judge_prompt(transcript, checks)

    assert "FACT CHECKS OF THE USER'S CLAIMS" in prompt
    assert '- Round 1: "AI writes 90% of code" -> misleading (https://x.org)' in prompt

    for empty in (None, {}, {1: FactCheckReport()}):
        assert "FACT CHECKS" not in build_judge_prompt(transcript, empty)


if __name__ == "__main__":

    print("=" * 50)
    print("     FACT CHECK + OPPONENT TOOLS TEST")
    print("=" * 50)

    test_grounding_rules()
    print("✅ Verdicts are grounded in successful tool results")

    EmbeddingService.set_embedder(HashingEmbedder())

    collection = f"tools-test-{uuid4()}"

    try:
        EvidenceIngestionService.ingest_documents(
            [SourceDocument(source="jevons.md", title="Jevons paradox",
                            source_type=SourceType.FILE, text=EVIDENCE_TEXT)],
            collection,
        )

        test_fact_checker_uses_tools_and_is_grounded(collection)
        print("✅ Fact-Checker calls tools and stores a grounded report")

        test_fact_checker_repairs_non_json_answer(collection)
        print("✅ Non-JSON final answer is repaired into a report")

        test_fact_checker_disabled_or_failing(collection)
        print("✅ Fact check off or failing: debate continues")

        test_opponent_uses_tools_and_fact_check(collection)
        print("✅ Opponent sees the fact check and calls tools")

        test_opponent_tool_failure_falls_back(collection)
        print("✅ Opponent tool failure falls back to a plain reply")

        test_judge_prompt_includes_fact_checks()
        print("✅ Judge prompt includes the fact checks")

    finally:
        EvidenceChunkRepository.delete_collection(collection)
        EmbeddingService.set_embedder(None)

    print("\n" + "=" * 50)
    print("✅ ALL FACT CHECK + OPPONENT TOOLS TESTS PASSED")
    print("=" * 50)
