# Reranker
# A cross-encoder reads question and passage together, so it orders candidates
# more precisely than embeddings, which encode each passage on its own.

import threading
from collections.abc import Sequence
from typing import Protocol

from manufacturing_rag.config import Settings


class Reranker(Protocol):
    def score(self, query: str, passages: Sequence[str]) -> list[float]:
        """Relevance of each passage to the query; higher is more relevant."""
        ...


class CrossEncoderReranker:
    """Local model (e.g. BAAI/bge-reranker-v2-m3), downloaded once."""

    def __init__(self, model_name: str, device: str | None):
        from sentence_transformers import CrossEncoder

        self.model_name = model_name
        self._model = CrossEncoder(model_name, device=device)
        self._lock = threading.Lock()  # one model call at a time across threads

    def score(self, query: str, passages: Sequence[str]) -> list[float]:
        if not passages:
            return []
        with self._lock:
            scores = self._model.predict([(query, passage) for passage in passages])
        return [float(s) for s in scores]


def build_reranker(settings: Settings) -> Reranker | None:
    if not settings.reranker_model:
        return None
    return CrossEncoderReranker(settings.reranker_model, settings.embedding_device)
