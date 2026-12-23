import threading
from abc import ABC, abstractmethod

import numpy as np

from config.rag import (
    EMBEDDING_BATCH_SIZE,
    EMBEDDING_CACHE_DIR,
    EMBEDDING_MODEL,
    EMBEDDING_THREADS,
)


class BaseEmbedder(ABC):

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> np.ndarray:
        """Return one L2-normalised row per text."""

    @abstractmethod
    def embed_query(self, text: str) -> np.ndarray:
        """Return one L2-normalised vector."""


class FastEmbedEmbedder(BaseEmbedder):
    """Local ONNX embeddings: free, offline after the first download."""

    def __init__(self, model_name: str = EMBEDDING_MODEL):

        # Imported here so tests with a fake embedder never load ONNX.
        from fastembed import TextEmbedding

        self._model = TextEmbedding(
            model_name=model_name,
            cache_dir=EMBEDDING_CACHE_DIR,
            threads=EMBEDDING_THREADS,
        )

    @staticmethod
    def _normalise(matrix: np.ndarray) -> np.ndarray:

        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0] = 1.0

        return matrix / norms

    def embed_documents(self, texts: list[str]) -> np.ndarray:

        if not texts:
            return np.zeros((0, 0), dtype=np.float32)

        matrix = np.array(
            list(self._model.embed(texts, batch_size=EMBEDDING_BATCH_SIZE)),
            dtype=np.float32,
        )

        return self._normalise(matrix)

    def embed_query(self, text: str) -> np.ndarray:

        # query_embed adds the retrieval instruction bge models expect.
        vector = np.array(
            list(self._model.query_embed([text]))[0],
            dtype=np.float32,
        )

        return self._normalise(vector[None, :])[0]


class EmbeddingService:
    """
    Same shape as LLMService: one shared embedder, created lazily,
    replaceable in tests with set_embedder().
    """

    _embedder: BaseEmbedder | None = None

    # API jobs run in threads; load the model once, not once per thread.
    _lock = threading.Lock()

    @classmethod
    def get_embedder(cls) -> BaseEmbedder:

        if cls._embedder is None:
            with cls._lock:
                if cls._embedder is None:
                    cls._embedder = FastEmbedEmbedder()

        return cls._embedder

    @classmethod
    def set_embedder(cls, embedder: BaseEmbedder | None):

        cls._embedder = embedder

    @classmethod
    def embed_documents(cls, texts: list[str]) -> np.ndarray:

        return cls.get_embedder().embed_documents(texts)

    @classmethod
    def embed_query(cls, text: str) -> np.ndarray:

        return cls.get_embedder().embed_query(text)
