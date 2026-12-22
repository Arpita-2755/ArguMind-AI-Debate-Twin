"""
Evidence reaches the Opponent: evidence_graph -> opponent_graph.

Fake LLM, fake embedder, fake Wikipedia; real PostgreSQL with a uuid
collection that is deleted at the end. No API quota used.
Run: python -m tests.test_opponent_evidence
"""

from uuid import uuid4

from db.repositories.evidence_chunk_repository import EvidenceChunkRepository
from graph.builder import evidence_graph, opponent_graph
from graph.enums import DebatePhase
from graph.state import DebateState
from prompts.opponent_prompt import (
    EVIDENCE_RULES,
    NO_EVIDENCE_RULES,
    build_opponent_prompt,
)
from schemas.debate_plan import DebatePlan
from schemas.evidence import Evidence, SourceDocument, SourceType
from services.debate_service import DebateService
from services.embedding_service import EmbeddingService
from services.evidence_ingestion_service import EvidenceIngestionService
from services.evidence_retrieval_service import EvidenceRetrievalService
from services.llm_service import LLMService
from services.providers.base import BaseLLMProvider
from services.wikipedia_service import WikipediaService
from tests.fake_embedder import HashingEmbedder


class RecordingProvider(BaseLLMProvider):

    def __init__(self):
        self.prompts = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return "Fake opponent reply."

    def generate_structured(self, prompt: str, schema):
        raise NotImplementedError


EVIDENCE_HEADING = "RETRIEVED EVIDENCE"

JEVONS = (
    "Jevons paradox: when software becomes cheaper to produce, total "
    "demand for software rises, which has historically increased demand "
    "for software engineers rather than reduced it."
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
    state.metadata["user_id"] = f"evidence-test-{uuid4()}"
    state.metadata["evidence_collection"] = collection
    # Calibrated for the fake embedder; bge uses RAG_MIN_SCORE.
    state.metadata["evidence_min_score"] = 0.2
    # This test covers the evidence rules without tools;
    # tools are tested in test_fact_check_and_tools.
    state.metadata["opponent_tools_enabled"] = False
    state.metadata["fact_check_enabled"] = False
    state.metadata.update(metadata)

    return state


def play_turn(state, user_argument):

    state = DebateService.start_turn(state, user_argument)
    state = DebateState(**evidence_graph.invoke(state))
    state = DebateState(**opponent_graph.invoke(state))

    return state


def test_prompt_sections():

    evidence = [
        Evidence(
            source="jevons.md",
            title="Jevons paradox",
            source_type=SourceType.FILE,
            content=JEVONS,
            relevance_score=0.8,
        )
    ]

    with_evidence = build_opponent_prompt(
        plan, "AI writes code cheaply.", [], None, evidence
    )

    assert EVIDENCE_HEADING in with_evidence
    assert "[E1] Jevons paradox (jevons.md)" in with_evidence
    assert JEVONS in with_evidence
    assert EVIDENCE_RULES in with_evidence
    assert NO_EVIDENCE_RULES not in with_evidence

    for empty in (None, []):

        prompt = build_opponent_prompt(
            plan, "AI writes code cheaply.", [], None, empty
        )

        assert EVIDENCE_HEADING not in prompt
        assert NO_EVIDENCE_RULES in prompt

    # Old positional call signature still works.
    prompt = build_opponent_prompt(plan, "AI writes code cheaply.")
    assert NO_EVIDENCE_RULES in prompt


def test_stored_evidence_reaches_opponent(provider, collection):

    EvidenceIngestionService.ingest_documents(
        [
            SourceDocument(
                source="jevons.md",
                title="Jevons paradox",
                source_type=SourceType.FILE,
                text=JEVONS,
            ),
            SourceDocument(
                source="bananas.md",
                title="Bananas",
                source_type=SourceType.FILE,
                text="Bananas are yellow tropical fruit rich in potassium.",
            ),
        ],
        collection,
    )

    state = new_state(collection, wikipedia_enabled=False)

    state = play_turn(
        state,
        "Cheaper software production means demand for engineers will fall.",
    )

    prompt = provider.prompts[-1]

    assert EVIDENCE_HEADING in prompt
    assert "[E1] Jevons paradox (jevons.md)" in prompt
    assert "Bananas are yellow" not in prompt
    assert state.debate_history[-1].opponent_argument == "Fake opponent reply."
    assert state.metadata["evidence_log"][1][0] == "jevons.md"


def test_wikipedia_fetched_once_per_debate(provider):

    collection = f"evidence-test-wiki-{uuid4()}"

    calls = []

    original_fetch = WikipediaService.fetch_for_topic

    def fake_fetch(topic):

        calls.append(topic)

        return [
            SourceDocument(
                source="https://en.wikipedia.org/wiki/Jevons_paradox",
                title="Jevons paradox",
                source_type=SourceType.WIKIPEDIA,
                text=JEVONS,
            )
        ]

    WikipediaService.fetch_for_topic = staticmethod(fake_fetch)

    try:
        state = new_state(collection)

        # Round 1: corpus empty -> Wikipedia fetched and used.
        state = play_turn(
            state,
            "Cheaper software production reduces demand for engineers.",
        )

        assert calls == [plan.topic]
        assert state.metadata["wikipedia_fetched"] is True
        assert "wikipedia.org/wiki/Jevons_paradox" in provider.prompts[-1]

        # Round 2: nothing clears the threshold, which would normally
        # trigger the fallback -> but it must not fetch a second time.
        state.current_round += 1
        state.metadata["evidence_min_score"] = 0.99
        state = play_turn(state, "Quantum chromodynamics gluon lattice.")

        assert len(calls) == 1
        assert state.metadata["evidence_log"][2] == []
        assert NO_EVIDENCE_RULES in provider.prompts[-1]

    finally:
        WikipediaService.fetch_for_topic = original_fetch
        EvidenceChunkRepository.delete_collection(collection)


def test_rag_disabled_and_failures_do_not_break_debate(provider, collection):

    state = new_state(collection, rag_enabled=False)
    state = play_turn(state, "Cheaper software means fewer engineers.")

    assert state.retrieved_evidence == []
    assert NO_EVIDENCE_RULES in provider.prompts[-1]

    original_retrieve = EvidenceRetrievalService.retrieve_for_turn

    def broken(*args, **kwargs):
        raise RuntimeError("embedding model unavailable")

    EvidenceRetrievalService.retrieve_for_turn = staticmethod(broken)

    try:
        state = new_state(collection)
        state = play_turn(state, "Cheaper software means fewer engineers.")

        assert state.retrieved_evidence == []
        assert state.debate_history[-1].opponent_argument == (
            "Fake opponent reply."
        )

    finally:
        EvidenceRetrievalService.retrieve_for_turn = original_retrieve


if __name__ == "__main__":

    print("=" * 50)
    print("     OPPONENT EVIDENCE TEST")
    print("=" * 50)

    test_prompt_sections()
    print("✅ Evidence section and citation rules only with evidence")

    provider = RecordingProvider()
    LLMService.set_provider(provider)
    EmbeddingService.set_embedder(HashingEmbedder())

    collection = f"evidence-test-{uuid4()}"

    try:
        test_stored_evidence_reaches_opponent(provider, collection)
        print("✅ Stored evidence reached the Opponent prompt")

        test_wikipedia_fetched_once_per_debate(provider)
        print("✅ Wikipedia fallback runs at most once per debate")

        test_rag_disabled_and_failures_do_not_break_debate(
            provider,
            collection,
        )
        print("✅ RAG off or failing: Opponent still answers")

    finally:
        EvidenceChunkRepository.delete_collection(collection)
        EmbeddingService.set_embedder(None)

    print("\n" + "=" * 50)
    print("✅ ALL OPPONENT EVIDENCE TESTS PASSED")
    print("=" * 50)
