from config.rag import DEFAULT_COLLECTION, RAG_MIN_SCORE
from config.tools import WEB_SEARCH_ENABLED
from tools.base import BaseTool, ToolRegistry
from tools.calculator import CalculatorTool
from tools.evidence_search import EvidenceSearchTool
from tools.web_search import WebSearchTool
from tools.wikipedia_lookup import WikipediaLookupTool


def build_debate_tools(metadata: dict | None = None) -> ToolRegistry:
    """The tools available in one debate, from its state.metadata."""

    metadata = metadata or {}

    tools: list[BaseTool] = [
        EvidenceSearchTool(
            collection=metadata.get("evidence_collection", DEFAULT_COLLECTION),
            min_score=metadata.get("evidence_min_score", RAG_MIN_SCORE),
        ),
        WikipediaLookupTool(),
        CalculatorTool(),
    ]

    if WEB_SEARCH_ENABLED and metadata.get("web_search_enabled", True):
        tools.insert(1, WebSearchTool())

    return ToolRegistry(tools)
