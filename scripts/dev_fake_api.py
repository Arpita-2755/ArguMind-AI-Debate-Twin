"""
Run the real API with a scripted AI, for frontend development.

    python -m scripts.dev_fake_api            # http://127.0.0.1:8000

Everything is real (FastAPI, auth, PostgreSQL, worker threads, progress
events) except the LLM, the embedder and evidence retrieval, which are
scripted: no API quota, no network, and nothing written to the shared
evidence library. Each fake LLM call pauses briefly so progress stages
are visible. Debates and memories it creates are real rows; use a
throwaway account.
"""

import json
import os
import time

import uvicorn

from schemas.debate_plan import DebatePlan
from schemas.evidence import Evidence, SourceType
from schemas.judge_result import JudgeResult
from schemas.reasoning_fingerprint import ReasoningFingerprint
from schemas.reasoning_profile import UserReasoningProfile
from schemas.reflection import ReflectionResult
from schemas.tool_calling import ToolCall, ToolResponse
from services.embedding_service import EmbeddingService
from services.evidence_retrieval_service import EvidenceRetrievalService
from services.llm_service import LLMService
from services.providers.base import BaseLLMProvider
from tests.fake_embedder import HashingEmbedder
from tools.base import ToolRegistry
from tools.calculator import CalculatorTool
from tools.web_search import WebSearchTool


class ScriptedSearch(WebSearchTool):
    """The real web_search tool, minus the network."""

    def search(self, query, max_results):
        time.sleep(0.5)
        return [{
            "title": "Research: quantifying GitHub Copilot's impact",
            "href": "https://github.blog/news-insights/research/",
            "body": "Developers completed tasks faster with Copilot; the study measures speed, not share of code.",
        }][:max_results]


def scripted_tools(metadata=None):
    return ToolRegistry([ScriptedSearch(), CalculatorTool()])


DELAY = float(os.getenv("FAKE_LLM_DELAY", "1.5"))

EVIDENCE = [
    Evidence(
        source="https://en.wikipedia.org/wiki/Jevons_paradox",
        title="Jevons paradox",
        source_type=SourceType.WIKIPEDIA,
        content="When a resource becomes cheaper to use, total demand for it often rises.",
        relevance_score=0.74,
    ),
    Evidence(
        source="https://en.wikipedia.org/wiki/Devin_(AI)",
        title="Devin (AI)",
        source_type=SourceType.WIKIPEDIA,
        content="Demos of autonomous coding agents were criticised for needing human fixes.",
        relevance_score=0.69,
    ),
]

OPPONENT_REPLIES = [
    "Your headline figure is doing a lot of work, and it doesn't survive scrutiny. "
    "GitHub's own research describes productivity gains, **not** a 95 percent share of all code. "
    "And even if code got cheaper to write, history suggests demand would rise rather than fall [E1].\n\n"
    "There is also the question of who answers for failures. Autonomous coding demos have needed "
    "humans to step in and repair their output [E2]. Until an AI can be held accountable for a "
    "production outage, someone with engineering judgement has to sign off.",
    "You've shifted from replacement to augmentation, which is a concession worth noting. "
    "If engineers spend less time typing and more time deciding what to build, the profession "
    "changes shape; it doesn't disappear [E1].\n\n"
    "The burden is still on you to show that the decisions, not just the keystrokes, can be automated.",
]

_round = {"n": 0}

# Varies per completed debate so the profile chart has a shape.
_SCORES = [5.5, 6.2, 5.8, 7.1, 7.6]
_debates = {"n": 0}


class ScriptedProvider(BaseLLMProvider):

    def generate(self, prompt):
        time.sleep(DELAY)
        return OPPONENT_REPLIES[0]

    def generate_structured(self, prompt, schema):

        time.sleep(DELAY)

        if schema is DebatePlan:
            return DebatePlan(
                topic="", category="Technology and work", difficulty="Intermediate",
                strategy="Separate typing code from engineering judgement; press on accountability and on demand effects.",
                ai_position="", rounds=5, opening_speaker="User",
            )
        if schema is JudgeResult:
            return JudgeResult(
                winner="Opponent", logic_score=7.5, evidence_score=6.0, clarity_score=8.0,
                persuasion_score=7.0, strengths=["Clear, confident framing", "Concrete examples"],
                weaknesses=["Statistics without sources", "Replacement and augmentation conflated"],
                summary="A lively debate. The user argued clearly but leaned on an unsourced statistic, "
                        "which the opponent took apart with evidence on demand and accountability.",
            )
        if schema is ReflectionResult:
            return ReflectionResult(
                reasoning_patterns=["Causal reasoning from a single statistic", "Appeal to trend"],
                strengths=["Direct thesis"], weaknesses=["Unverified numbers"],
                assumptions=["Automation reduces demand for labour"], fallacies=["Hasty generalisation"],
                evidence_usage="One headline figure, unsourced", overall_reasoning_quality=5.5,
                summary="You argue directly and with conviction, but your case rested on one number you didn't source.",
            )
        if schema is ReasoningFingerprint:
            score = _SCORES[_debates["n"] % len(_SCORES)]
            _debates["n"] += 1
            return ReasoningFingerprint(
                reasoning_style=["quantitative", "assertive"],
                strongest_reasoning_patterns=["Clear causal chains"],
                weakest_reasoning_patterns=["Empirical support"],
                evidence_style="Single headline statistics", argument_style=["direct"],
                common_assumptions=["Automation reduces demand for labour"],
                fallacy_tendencies=["Hasty generalisation"],
                reasoning_strengths=["Clear structure", "Commits to a position"],
                reasoning_weaknesses=["Rarely cites sources for numbers", "Overlooks demand effects"],
                overall_reasoning_score=score, profile_summary="",
            )
        if schema is UserReasoningProfile:
            return UserReasoningProfile(
                reasoning_style=["quantitative", "assertive"],
                strongest_reasoning_patterns=["Clear causal chains"],
                weakest_reasoning_patterns=["Empirical support"],
                evidence_style="Single headline statistics", argument_style=["direct"],
                common_assumptions=["Automation reduces demand for labour"],
                fallacy_tendencies=["Hasty generalisation"],
                reasoning_strengths=["Clear structure", "Commits to a position"],
                reasoning_weaknesses=["Rarely cites sources for numbers", "Overlooks demand effects"],
                overall_reasoning_score=5.5, debates_analyzed=1,
                profile_summary="A direct, quantitative debater who builds clear causal chains but tends "
                                "to rest them on a single unsourced statistic.",
            )
        raise ValueError(f"Scripted provider has no answer for {schema.__name__}")

    def generate_with_tools(self, messages, tools):

        time.sleep(DELAY)
        system = messages[0].content or ""

        if "You are a rigorous, neutral fact-checker" in system:
            # A real tool call first, so grounding runs as in production.
            if not any(m.role == "tool" for m in messages):
                return ToolResponse(tool_calls=[ToolCall(
                    id="fake-search", name="web_search",
                    arguments={"query": "GitHub Copilot share of code written"},
                )])
            return ToolResponse(content=json.dumps({
                "checks": [
                    {"claim": "Copilot writes 95 percent of code", "verdict": "misleading",
                     "explanation": "GitHub's research reports productivity gains, not a 95% share of all code.",
                     "sources": ["https://github.blog/news-insights/research/"]},
                    {"claim": "Developer jobs fell by half since 2022", "verdict": "unverified",
                     "explanation": "No reliable source confirmed or refuted this figure.", "sources": []},
                ],
                "summary": "",
            }))

        reply = OPPONENT_REPLIES[_round["n"] % len(OPPONENT_REPLIES)]
        _round["n"] += 1
        return ToolResponse(content=reply)


def main():

    LLMService.set_provider(ScriptedProvider())
    EmbeddingService.set_embedder(HashingEmbedder())
    import agents.fact_check_agent
    import agents.opponent

    agents.fact_check_agent.build_debate_tools = scripted_tools
    agents.opponent.build_debate_tools = scripted_tools

    EvidenceRetrievalService.retrieve_for_turn = staticmethod(
        lambda *args, **kwargs: (list(EVIDENCE), False)
    )

    from app.main import app

    # HOST=0.0.0.0 inside a container (docker-compose.ci.yml).
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))

    print(f"ArguMind API with a SCRIPTED AI on http://{host}:{port} (docs at /docs)")
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
