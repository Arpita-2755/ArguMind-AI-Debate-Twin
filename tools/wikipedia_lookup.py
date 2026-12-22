from pydantic import BaseModel, Field

from services.wikipedia_service import WikipediaService
from tools.base import BaseTool


class WikipediaLookupArgs(BaseModel):
    query: str = Field(
        min_length=2,
        max_length=200,
        description="Subject to look up, e.g. 'Jevons paradox'.",
    )


class WikipediaLookupTool(BaseTool):

    name = "wikipedia_lookup"
    description = (
        "Look up a subject on Wikipedia and return the introduction of "
        "the best-matching article with its URL. Good for definitions, "
        "background and well-established facts."
    )
    args_schema = WikipediaLookupArgs
    timeout_seconds = 20.0
    max_output_chars = 2000

    def run(self, args: WikipediaLookupArgs) -> str:

        titles = WikipediaService.search_titles(args.query, limit=1)

        if not titles:
            return "No Wikipedia article found."

        document = WikipediaService.fetch_summary(titles[0])

        if document is None:
            return "No Wikipedia article found."

        return f"{document.title}\nURL: {document.source}\n{document.text}"
