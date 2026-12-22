import re
from urllib.parse import quote

import requests

from config.rag import (
    WIKIPEDIA_LANGUAGE,
    WIKIPEDIA_MAX_ARTICLES,
    WIKIPEDIA_MAX_CHARS_PER_ARTICLE,
    WIKIPEDIA_USER_AGENT,
)
from schemas.evidence import SourceDocument, SourceType


# Debate topics are questions ("Should AI replace software engineers?");
# search works better on the subject words alone.
_QUESTION_WORDS = re.compile(
    r"^(should|would|could|can|is|are|does|do|will|has|have|was|were)\s+",
    re.IGNORECASE,
)

# Sections that are lists of links rather than prose.
_TRAILING_SECTIONS = re.compile(
    r"\n=+\s*(See also|References|Notes|Further reading|External links|"
    r"Bibliography|Sources)\s*=+.*",
    re.DOTALL,
)


class WikipediaService:
    """Free Wikipedia API (no key). Used only as a RAG fallback."""

    TIMEOUT_SECONDS = 15

    @staticmethod
    def _api_url() -> str:
        return f"https://{WIKIPEDIA_LANGUAGE}.wikipedia.org/w/api.php"

    @staticmethod
    def _page_url(title: str) -> str:
        return (
            f"https://{WIKIPEDIA_LANGUAGE}.wikipedia.org/wiki/"
            f"{quote(title.replace(' ', '_'))}"
        )

    @classmethod
    def _get(cls, params: dict) -> dict:

        response = requests.get(
            cls._api_url(),
            params={**params, "format": "json", "formatversion": 2},
            headers={"User-Agent": WIKIPEDIA_USER_AGENT},
            timeout=cls.TIMEOUT_SECONDS,
        )

        response.raise_for_status()

        return response.json()

    @staticmethod
    def build_search_query(topic: str) -> str:

        query = topic.strip().rstrip("?").strip()

        return _QUESTION_WORDS.sub("", query)

    @staticmethod
    def clean_extract(text: str) -> str:

        text = _TRAILING_SECTIONS.sub("", text)

        # "== History ==" headings become blank-line paragraph breaks.
        text = re.sub(r"\n=+[^=\n]+=+\n", "\n\n", text)

        return text.strip()

    @classmethod
    def search_titles(
        cls,
        topic: str,
        limit: int = WIKIPEDIA_MAX_ARTICLES,
    ) -> list[str]:

        data = cls._get({
            "action": "query",
            "list": "search",
            "srsearch": cls.build_search_query(topic),
            "srlimit": limit,
        })

        return [
            result["title"]
            for result in data.get("query", {}).get("search", [])
        ]

    @classmethod
    def fetch_article(cls, title: str) -> SourceDocument | None:

        data = cls._get({
            "action": "query",
            "prop": "extracts",
            "explaintext": 1,
            "redirects": 1,
            "titles": title,
        })

        pages = data.get("query", {}).get("pages", [])

        if not pages or pages[0].get("missing"):
            return None

        page = pages[0]

        text = cls.clean_extract(page.get("extract", ""))

        if not text:
            return None

        return SourceDocument(
            source=cls._page_url(page["title"]),
            title=page["title"],
            source_type=SourceType.WIKIPEDIA,
            text=text[:WIKIPEDIA_MAX_CHARS_PER_ARTICLE],
        )

    @classmethod
    def fetch_summary(cls, title: str) -> SourceDocument | None:
        """Only the article's introduction (for the lookup tool)."""

        data = cls._get({
            "action": "query",
            "prop": "extracts",
            "exintro": 1,
            "explaintext": 1,
            "redirects": 1,
            "titles": title,
        })

        pages = data.get("query", {}).get("pages", [])

        if not pages or pages[0].get("missing"):
            return None

        text = (pages[0].get("extract") or "").strip()

        if not text:
            return None

        return SourceDocument(
            source=cls._page_url(pages[0]["title"]),
            title=pages[0]["title"],
            source_type=SourceType.WIKIPEDIA,
            text=text,
        )

    @classmethod
    def fetch_for_topic(cls, topic: str) -> list[SourceDocument]:

        documents = []

        for title in cls.search_titles(topic):

            document = cls.fetch_article(title)

            if document is not None:
                documents.append(document)

        return documents
