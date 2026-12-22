import hashlib
import re

import numpy as np

from services.embedding_service import BaseEmbedder


class HashingEmbedder(BaseEmbedder):
    """
    Deterministic bag-of-words embedder for tests: no model download,
    and texts that share words score higher, which is enough to test
    ranking, thresholds and plumbing.
    """

    DIMENSIONS = 384

    def __init__(self):
        self.document_calls = 0
        self.embedded_texts = 0

    def _vector(self, text: str) -> np.ndarray:

        vector = np.zeros(self.DIMENSIONS, dtype=np.float32)

        for word in re.findall(r"[a-z]+", text.lower()):

            if len(word) < 3:
                continue

            index = int(hashlib.md5(word.encode()).hexdigest(), 16)

            vector[index % self.DIMENSIONS] += 1.0

        norm = np.linalg.norm(vector)

        return vector / norm if norm else vector

    def embed_documents(self, texts: list[str]) -> np.ndarray:

        self.document_calls += 1
        self.embedded_texts += len(texts)

        return np.array([self._vector(t) for t in texts], dtype=np.float32)

    def embed_query(self, text: str) -> np.ndarray:

        return self._vector(text)
