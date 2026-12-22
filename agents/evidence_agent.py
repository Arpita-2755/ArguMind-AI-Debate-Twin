from agents.base_agent import BaseAgent
from config.rag import DEFAULT_COLLECTION, RAG_MIN_SCORE, WIKIPEDIA_ENABLED
from services.evidence_retrieval_service import EvidenceRetrievalService


class EvidenceAgent(BaseAgent):
    """
    Runs before each Opponent turn: retrieves evidence for the topic
    plus the user's current argument into state.retrieved_evidence.

    Wikipedia is fetched at most once per debate. Any failure leaves
    the evidence empty, so the Opponent falls back to argue without
    sources instead of the debate crashing.
    """

    def __init__(self):
        super().__init__("Evidence")

    def run(self, state):

        metadata = state.metadata

        if not metadata.get("rag_enabled", True):
            state.retrieved_evidence = []
            return state

        user_argument = (
            state.debate_history[-1].user_argument
            if state.debate_history
            else None
        )

        allow_wikipedia = (
            WIKIPEDIA_ENABLED
            and metadata.get("wikipedia_enabled", True)
            and not metadata.get("wikipedia_fetched", False)
        )

        try:
            evidence, used_wikipedia = (
                EvidenceRetrievalService.retrieve_for_turn(
                    topic=state.topic,
                    user_argument=user_argument,
                    collection=metadata.get(
                        "evidence_collection",
                        DEFAULT_COLLECTION,
                    ),
                    allow_wikipedia=allow_wikipedia,
                    min_score=metadata.get(
                        "evidence_min_score",
                        RAG_MIN_SCORE,
                    ),
                )
            )
        except Exception as error:
            print(f"Evidence retrieval failed: {error}")
            evidence, used_wikipedia = [], False

        if used_wikipedia:
            metadata["wikipedia_fetched"] = True

        state.retrieved_evidence = evidence

        # Which sources were shown to the Opponent in each round.
        metadata.setdefault("evidence_log", {})[state.current_round] = [
            item.source
            for item in evidence
        ]

        return state
