from pydantic import BaseModel, Field

from tools.base import BaseTool


class WebSearchArgs(BaseModel):
    query: str = Field(
        min_length=2,
        max_length=200,
        description="Search query, a few specific keywords.",
    )
    # No hard maximum in the schema: Groq rejects a whole response when
    # a call breaks it (e.g. max_results=10). Larger values are clamped.
    max_results: int = Field(
        default=3,
        ge=1,
        description="How many results to return (1-5).",
    )


class WebSearchTool(BaseTool):
    """DuckDuckGo via the ddgs package: free, no API key."""

    name = "web_search"
    description = (
        "Search the web (DuckDuckGo). Returns titles, URLs and short "
        "snippets. Use it to check recent facts, statistics or events. "
        "Snippets can be wrong or outdated; prefer reputable sources."
    )
    args_schema = WebSearchArgs
    timeout_seconds = 15.0

    MAX_RESULTS = 5

    # ddgs scrapes these engines without keys; any one of them can
    # refuse or come back empty at a given moment, and failures are
    # fast, so walk the chain until one answers.
    BACKENDS = ("auto", "yahoo", "duckduckgo", "brave", "mojeek", "startpage")

    def search(self, query: str, max_results: int) -> list[dict]:

        from ddgs import DDGS

        failures = []

        for backend in self.BACKENDS:

            try:
                results = DDGS(timeout=5).text(
                    query,
                    max_results=max_results,
                    backend=backend,
                )
            except Exception as error:
                failures.append(f"{backend}: {error}")
                continue

            if results:
                return list(results)

            failures.append(f"{backend}: no results")

        raise RuntimeError(
            "web search is unavailable right now (all search engines "
            "refused or returned nothing). Use wikipedia_lookup or "
            "search_evidence instead."
        )

    def run(self, args: WebSearchArgs) -> str:

        results = self.search(args.query, min(args.max_results, self.MAX_RESULTS))

        if not results:
            return "No results."

        lines = []

        for number, item in enumerate(results, start=1):

            snippet = " ".join((item.get("body") or "").split())[:400]

            lines.append(
                f"[{number}] {item.get('title', '').strip()}\n"
                f"URL: {item.get('href', '')}\n"
                f"{snippet}"
            )

        return "\n\n".join(lines)
