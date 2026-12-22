"""
RAG pipeline tests: chunking, loading, ingestion, retrieval, fallback.

Uses a fake embedder and a fake Wikipedia (no downloads, no network)
and a uuid collection in PostgreSQL, deleted at the end.
Run: python -m tests.test_rag_pipeline
"""

import tempfile
from pathlib import Path
from uuid import uuid4

from db.repositories.evidence_chunk_repository import EvidenceChunkRepository
from schemas.evidence import SourceDocument, SourceType
from services.document_loader import DocumentLoader
from services.embedding_service import EmbeddingService
from services.evidence_ingestion_service import EvidenceIngestionService
from services.evidence_retrieval_service import EvidenceRetrievalService
from services.text_chunker import TextChunker
from services.wikipedia_service import WikipediaService
from tests.fake_embedder import HashingEmbedder


JEVONS = (
    "Jevons paradox describes how cheaper software production tends to "
    "increase total demand for software, and with it demand for engineers."
)

ACCOUNTABILITY = (
    "Accountability for safety critical software failures rests with human "
    "engineers who sign off on the system design."
)

BANANAS = "Bananas are a yellow tropical fruit rich in potassium."


def file_doc(source, text):

    return SourceDocument(
        source=source,
        title=source,
        source_type=SourceType.FILE,
        text=text,
    )


# ========================================
# Chunker
# ========================================

def test_chunker_keeps_short_text_whole():

    assert TextChunker.chunk("One paragraph.\n\nAnother one.") == [
        "One paragraph.\n\nAnother one."
    ]

    assert TextChunker.chunk("") == []
    assert TextChunker.chunk("   \n\n  ") == []


def test_chunker_respects_max_chars_and_overlaps():

    sentences = [f"Sentence number {i} talks about topic {i}." for i in range(60)]

    text = " ".join(sentences)

    chunks = TextChunker.chunk(text, max_chars=300, overlap_chars=80)

    assert len(chunks) > 1
    assert all(len(chunk) <= 300 for chunk in chunks)

    # Every sentence survives chunking.
    joined = " ".join(chunks)
    assert all(sentence in joined for sentence in sentences)

    # Consecutive chunks share text (overlap).
    last_sentence_of_first = chunks[0].split("\n\n")[-1]
    assert last_sentence_of_first in chunks[1]


def test_chunker_hard_cuts_unbroken_text():

    chunks = TextChunker.chunk("x" * 1000, max_chars=300, overlap_chars=0)

    assert all(len(chunk) <= 300 for chunk in chunks)
    assert "".join(chunks) == "x" * 1000


# ========================================
# Loader
# ========================================

def test_loader_reads_supported_files_only():

    with tempfile.TemporaryDirectory() as folder:

        root = Path(folder)

        (root / "nested").mkdir()
        (root / "ai_jobs.md").write_text(JEVONS, encoding="utf-8")
        (root / "nested" / "law.txt").write_text(ACCOUNTABILITY, encoding="utf-8")
        (root / "image.png").write_bytes(b"\x89PNG")
        (root / "empty.txt").write_text("   ", encoding="utf-8")

        documents = DocumentLoader.load_folder(root)

    sources = sorted(document.source for document in documents)

    assert sources == ["ai_jobs.md", "nested/law.txt"]
    assert all(d.source_type == SourceType.FILE for d in documents)
    assert {d.title for d in documents} == {"ai jobs", "law"}

    assert DocumentLoader.load_folder(Path("does/not/exist")) == []


# ========================================
# Wikipedia helpers (no network)
# ========================================

def test_wikipedia_query_and_cleaning():

    assert (
        WikipediaService.build_search_query(
            "Should AI replace software engineers?"
        )
        == "AI replace software engineers"
    )

    raw = (
        "Intro text.\n\n== History ==\nOld story.\n"
        "\n== See also ==\n* Link one\n* Link two"
    )

    cleaned = WikipediaService.clean_extract(raw)

    assert "Intro text." in cleaned
    assert "Old story." in cleaned
    assert "See also" not in cleaned
    assert "Link one" not in cleaned
    assert "==" not in cleaned


# ========================================
# Ingestion + retrieval (PostgreSQL)
# ========================================

def test_ingestion_is_idempotent(collection, embedder):

    documents = [
        file_doc("jevons.md", JEVONS),
        file_doc("accountability.md", ACCOUNTABILITY),
        file_doc("copy-of-jevons.md", JEVONS),
    ]

    added = EvidenceIngestionService.ingest_documents(documents, collection)

    # The copy has identical text, so it is stored once.
    assert added == 2

    calls_before = embedder.embedded_texts

    added_again = EvidenceIngestionService.ingest_documents(
        documents,
        collection,
    )

    assert added_again == 0
    assert embedder.embedded_texts == calls_before, (
        "Already-stored chunks must not be embedded again"
    )

    EvidenceIngestionService.ingest_documents(
        [file_doc("bananas.md", BANANAS)],
        collection,
    )

    chunks, matrix = EvidenceChunkRepository.load_collection(collection)

    assert len(chunks) == 3
    assert matrix.shape == (3, HashingEmbedder.DIMENSIONS)


def test_retrieval_ranks_relevant_evidence_first(collection):

    results = EvidenceRetrievalService.retrieve(
        "Will cheaper software increase demand for engineers?",
        collection,
        top_k=3,
        min_score=0.0,
    )

    assert results[0].source == "jevons.md"
    assert results[0].relevance_score >= results[-1].relevance_score

    assert all(
        0.0 <= evidence.relevance_score <= 1.0001
        for evidence in results
    )


def test_retrieval_min_score_filters_noise(collection):

    results = EvidenceRetrievalService.retrieve(
        "cheaper software demand engineers",
        collection,
        top_k=5,
        min_score=0.3,
    )

    sources = {evidence.source for evidence in results}

    assert "jevons.md" in sources
    assert "bananas.md" not in sources


def test_retrieval_caps_chunks_per_source(embedder):

    collection = f"rag-test-cap-{uuid4()}"

    try:
        long_text = "\n\n".join(
            f"Paragraph {i}: software engineers and automation tools. " * 6
            for i in range(8)
        )

        EvidenceIngestionService.ingest_documents(
            [file_doc("long.md", long_text)],
            collection,
        )

        results = EvidenceRetrievalService.retrieve(
            "software engineers automation",
            collection,
            top_k=5,
            min_score=0.0,
        )

        assert len(results) == EvidenceRetrievalService.MAX_PER_SOURCE

    finally:
        EvidenceChunkRepository.delete_collection(collection)


def test_empty_collection_returns_nothing():

    assert EvidenceRetrievalService.retrieve(
        "anything",
        f"rag-test-empty-{uuid4()}",
    ) == []


def test_wikipedia_fallback_only_when_corpus_is_thin():

    collection = f"rag-test-fallback-{uuid4()}"

    fetched_topics = []

    original_fetch = WikipediaService.fetch_for_topic

    def fake_fetch(topic):

        fetched_topics.append(topic)

        return [
            SourceDocument(
                source="https://en.wikipedia.org/wiki/Fake_Article",
                title="Fake Article",
                source_type=SourceType.WIKIPEDIA,
                text=JEVONS + "\n\n" + ACCOUNTABILITY,
            )
        ]

    WikipediaService.fetch_for_topic = staticmethod(fake_fetch)

    try:
        # Empty corpus -> fallback runs and its chunks are retrievable.
        evidence, used = EvidenceRetrievalService.retrieve_for_turn(
            "Should AI replace software engineers?",
            "Cheaper software means fewer engineers are needed.",
            collection,
            allow_wikipedia=True,
            min_score=0.2,
        )

        assert used is True
        assert fetched_topics == ["Should AI replace software engineers?"]
        assert evidence
        assert evidence[0].source_type == SourceType.WIKIPEDIA

        # Fallback disabled -> no fetch.
        _, used = EvidenceRetrievalService.retrieve_for_turn(
            "Some topic with nothing stored",
            "argument",
            f"rag-test-nofetch-{uuid4()}",
            allow_wikipedia=False,
        )

        assert used is False
        assert len(fetched_topics) == 1

    finally:
        WikipediaService.fetch_for_topic = original_fetch
        EvidenceChunkRepository.delete_collection(collection)


def test_wikipedia_failure_does_not_raise():

    original_fetch = WikipediaService.fetch_for_topic

    def broken_fetch(topic):
        raise ConnectionError("offline")

    WikipediaService.fetch_for_topic = staticmethod(broken_fetch)

    try:
        evidence, used = EvidenceRetrievalService.retrieve_for_turn(
            "Offline topic",
            "argument",
            f"rag-test-offline-{uuid4()}",
            allow_wikipedia=True,
        )

        assert evidence == []
        assert used is False

    finally:
        WikipediaService.fetch_for_topic = original_fetch


if __name__ == "__main__":

    print("=" * 50)
    print("     RAG PIPELINE TESTS")
    print("=" * 50)

    test_chunker_keeps_short_text_whole()
    test_chunker_respects_max_chars_and_overlaps()
    test_chunker_hard_cuts_unbroken_text()
    print("✅ Chunker")

    test_loader_reads_supported_files_only()
    print("✅ Document loader")

    test_wikipedia_query_and_cleaning()
    print("✅ Wikipedia query building and cleaning")

    embedder = HashingEmbedder()
    EmbeddingService.set_embedder(embedder)

    collection = f"rag-test-{uuid4()}"

    try:
        test_ingestion_is_idempotent(collection, embedder)
        print("✅ Ingestion stores each chunk once")

        test_retrieval_ranks_relevant_evidence_first(collection)
        test_retrieval_min_score_filters_noise(collection)
        test_retrieval_caps_chunks_per_source(embedder)
        test_empty_collection_returns_nothing()
        print("✅ Retrieval ranking, threshold and per-source cap")

        test_wikipedia_fallback_only_when_corpus_is_thin()
        test_wikipedia_failure_does_not_raise()
        print("✅ Wikipedia fallback and offline safety")

    finally:
        EvidenceChunkRepository.delete_collection(collection)
        EmbeddingService.set_embedder(None)

    print("\n" + "=" * 50)
    print("✅ ALL RAG PIPELINE TESTS PASSED")
    print("=" * 50)
