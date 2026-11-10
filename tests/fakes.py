"""Stand-ins for models, so tests never download or run one."""

import hashlib
import math
import re

from docling_core.transforms.chunker.tokenizer.base import BaseTokenizer

from manufacturing_rag.ingestion.embeddings import EMBEDDING_DIMENSIONS


def _axis(text: str, dimensions: int) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest(), 16) % dimensions


class WordTokenizer(BaseTokenizer):
    """Counts words: no tokenizer download in tests."""

    max_tokens: int = 30

    def count_tokens(self, text):
        return len(text.split())

    def get_max_tokens(self):
        return self.max_tokens

    def get_tokenizer(self):
        return None


class FakeEmbedder:
    """Deterministic one-hot vectors, chosen by a hash of the whole text."""

    def __init__(self, model_name="fake-model", dimensions=EMBEDDING_DIMENSIONS, value=1.0):
        self.model_name = model_name
        self.dimensions = dimensions
        self.value = value
        self.calls = 0

    def embed_documents(self, texts):
        self.calls += 1
        vectors = []
        for text in texts:
            vector = [0.0] * self.dimensions
            vector[_axis(text, self.dimensions)] = self.value
            vectors.append(vector)
        return vectors

    def embed_query(self, text):
        return self.embed_documents([text])[0]


class BagOfWordsEmbedder:
    """Texts sharing words get similar vectors: a tiny model of 'meaning'."""

    model_name = "fake-model"

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text):
        vector = [0.0] * EMBEDDING_DIMENSIONS
        for word in re.findall(r"\w+", text.lower()):
            vector[_axis(word, EMBEDDING_DIMENSIONS)] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]


class ConstantEmbedder(BagOfWordsEmbedder):
    """Same vector for every text: vector search cannot tell passages apart."""

    def embed_query(self, text):
        return [1.0] + [0.0] * (EMBEDDING_DIMENSIONS - 1)


class LookupEmbedder(BagOfWordsEmbedder):
    """Fixed vectors for chosen texts; bag of words for the rest."""

    def __init__(self, vectors):
        self.vectors = vectors

    def embed_query(self, text):
        return self.vectors.get(text) or super().embed_query(text)
