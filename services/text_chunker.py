import re

from config.rag import CHUNK_MAX_CHARS, CHUNK_OVERLAP_CHARS


_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


class TextChunker:
    """
    Deterministic, paragraph-aware chunking (no LLM).

    Paragraphs are packed together up to max_chars. A paragraph that is
    too long on its own is split on sentence boundaries. Each chunk starts
    with the last sentences of the previous one (up to overlap_chars), so
    a fact that straddles a boundary is still retrievable.
    """

    @staticmethod
    def _split_long(text: str, max_chars: int) -> list[str]:

        sentences = [
            s.strip()
            for s in _SENTENCE_END.split(text)
            if s.strip()
        ]

        pieces = []

        for sentence in sentences:

            # A single "sentence" longer than max_chars (tables, lists):
            # hard-cut it so no chunk is unbounded.
            while len(sentence) > max_chars:
                pieces.append(sentence[:max_chars])
                sentence = sentence[max_chars:]

            if sentence:
                pieces.append(sentence)

        return pieces

    @staticmethod
    def _tail(text: str, overlap_chars: int) -> str:

        if overlap_chars <= 0:
            return ""

        sentences = [
            s.strip()
            for s in _SENTENCE_END.split(text)
            if s.strip()
        ]

        tail = []
        length = 0

        for sentence in reversed(sentences):

            if length + len(sentence) > overlap_chars:
                break

            tail.insert(0, sentence)
            length += len(sentence) + 1

        return " ".join(tail)

    @classmethod
    def chunk(
        cls,
        text: str,
        max_chars: int = CHUNK_MAX_CHARS,
        overlap_chars: int = CHUNK_OVERLAP_CHARS,
    ) -> list[str]:

        paragraphs = [
            " ".join(p.split())
            for p in re.split(r"\n\s*\n", text or "")
        ]

        units = []

        for paragraph in paragraphs:

            if not paragraph:
                continue

            if len(paragraph) <= max_chars:
                units.append(paragraph)
            else:
                units.extend(cls._split_long(paragraph, max_chars))

        chunks = []
        current = ""

        for unit in units:

            candidate = f"{current}\n\n{unit}" if current else unit

            if len(candidate) <= max_chars:
                current = candidate
                continue

            chunks.append(current)

            overlap = cls._tail(current, overlap_chars)

            if overlap and len(overlap) + len(unit) + 2 <= max_chars:
                current = f"{overlap}\n\n{unit}"
            else:
                current = unit

        if current:
            chunks.append(current)

        return chunks
