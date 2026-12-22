"""
LIVE RAG check: real bge-small embeddings, real Wikipedia, and ONE real
Opponent LLM call. Uses a uuid collection that is deleted afterwards.

First run downloads the ~70 MB embedding model into .cache/.
Run: python -m tests.test_rag_live
"""

from uuid import uuid4

from config.rag import RAG_MIN_SCORE
from db.repositories.evidence_chunk_repository import EvidenceChunkRepository
from graph.builder import evidence_graph, opponent_graph
from graph.enums import DebatePhase
from graph.state import DebateState
from schemas.debate_plan import DebatePlan
from services.debate_service import DebateService
from services.evidence_ingestion_service import EvidenceIngestionService
from services.evidence_retrieval_service import EvidenceRetrievalService


TOPIC = "Should AI replace software engineers?"

USER_ARGUMENT = (
    "AI coding assistants already write a large share of code, so companies "
    "will simply need far fewer software engineers."
)


collection = f"rag-live-{uuid4()}"

print("=" * 50)
print("     LIVE RAG TEST")
print("=" * 50)

try:
    print("\n[1/3] Wikipedia -> chunks -> bge embeddings -> PostgreSQL ...")

    added = EvidenceIngestionService.ingest_wikipedia(TOPIC, collection)

    chunks, matrix = EvidenceChunkRepository.load_collection(collection)

    print(f"Stored {added} chunks from {len({c.source for c in chunks})} articles")

    assert added > 0
    assert matrix.shape[1] == 384

    print("\n[2/3] Retrieval for the user's argument ...")

    query = EvidenceRetrievalService.build_query(TOPIC, USER_ARGUMENT)

    ranked = EvidenceRetrievalService.retrieve(
        query, collection, top_k=8, min_score=0.0
    )

    for item in ranked:
        marker = "kept" if item.relevance_score >= RAG_MIN_SCORE else "cut "
        print(
            f"  {marker} {item.relevance_score:.3f}  {item.title}: "
            f"{item.content[:70]!r}"
        )

    unrelated = EvidenceRetrievalService.retrieve(
        "Recipe for banana bread with walnuts", collection, top_k=1,
        min_score=0.0,
    )

    print(f"  unrelated query best score: {unrelated[0].relevance_score:.3f}")

    assert ranked[0].relevance_score > unrelated[0].relevance_score

    print("\n[3/3] One real Opponent call with evidence ...")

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

    state.metadata["user_id"] = f"rag-live-{uuid4()}"
    state.metadata["evidence_collection"] = collection
    # Corpus was just fetched; don't fetch again.
    state.metadata["wikipedia_enabled"] = False

    state = DebateService.start_turn(state, USER_ARGUMENT)
    state = DebateState(**evidence_graph.invoke(state))

    print(f"Evidence given to the Opponent: {len(state.retrieved_evidence)}")

    for number, item in enumerate(state.retrieved_evidence, start=1):
        print(f"  [E{number}] {item.title} ({item.relevance_score:.3f})")

    state = DebateState(**opponent_graph.invoke(state))

    reply = state.debate_history[-1].opponent_argument

    print("\n---------- OPPONENT ----------\n")
    print(reply)
    print(f"\n({len(reply.split())} words)")

    assert reply.strip()

finally:
    EvidenceChunkRepository.delete_collection(collection)

print("\n" + "=" * 50)
print("✅ LIVE RAG TEST FINISHED (read the reply for citation quality)")
print("=" * 50)
