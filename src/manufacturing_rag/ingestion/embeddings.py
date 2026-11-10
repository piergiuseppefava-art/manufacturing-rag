# Embedding Models
# Built from Settings, like the chat models in llm.py.

import threading
from collections.abc import Sequence
from typing import Protocol

from manufacturing_rag.config import Settings

# Must match vector(1024) in db/migrations/0001_rag_schema.sql.
EMBEDDING_DIMENSIONS = 1024


class Embedder(Protocol):
    model_name: str

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class SentenceTransformerEmbedder:
    """Local model (default BAAI/bge-m3), downloaded once from Hugging Face."""

    def __init__(self, model_name: str, device: str | None, batch_size: int):
        # Imported here: loads PyTorch, which the API process may not need.
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self._model = SentenceTransformer(model_name, device=device)
        self._batch_size = batch_size
        # The API embeds queries from several threads; one model call at a time.
        self._lock = threading.Lock()
        dimensions = self._model.get_embedding_dimension()
        if dimensions != EMBEDDING_DIMENSIONS:
            raise ValueError(
                f"{model_name} produces {dimensions} dimensions, "
                f"the database stores {EMBEDDING_DIMENSIONS}"
            )

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        with self._lock:
            vectors = self._model.encode_document(
                list(texts), batch_size=self._batch_size, normalize_embeddings=True
            )
        return vectors.tolist()

    def embed_query(self, text: str) -> list[float]:
        with self._lock:
            return self._model.encode_query(text, normalize_embeddings=True).tolist()


class OpenAIEmbedder:
    """OpenAI embeddings reduced to EMBEDDING_DIMENSIONS. Sends text to OpenAI."""

    def __init__(self, model_name: str, settings: Settings):
        from langchain_openai import OpenAIEmbeddings

        if settings.openai_api_key is None:
            raise ValueError(f"OPENAI_API_KEY is not set: it is needed for {model_name!r}")

        self.model_name = model_name
        self._client = OpenAIEmbeddings(
            model=model_name,
            dimensions=EMBEDDING_DIMENSIONS,
            api_key=settings.openai_api_key,
            max_retries=settings.max_retries,
        )

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return self._client.embed_documents(list(texts))

    def embed_query(self, text: str) -> list[float]:
        return self._client.embed_query(text)


def build_embedder(settings: Settings) -> Embedder:
    if settings.embedding_model.startswith("text-embedding-"):
        return OpenAIEmbedder(settings.embedding_model, settings)
    return SentenceTransformerEmbedder(
        settings.embedding_model, settings.embedding_device, settings.embedding_batch_size
    )
