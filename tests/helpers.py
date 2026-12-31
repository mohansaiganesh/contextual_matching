"""Small stand-ins so that tests need no GPU, network or downloaded model."""

import time
import zlib
from types import SimpleNamespace

import numpy as np
from torch import nn


class FakeGroq:
    """Records prompts and returns numbered descriptions, or raises queued errors first."""

    def __init__(self, errors=()):
        self.prompts = []
        self.errors = list(errors)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, messages, **_):
        if self.errors:
            raise self.errors.pop(0)
        self.prompts.append(messages[0]["content"])
        message = SimpleNamespace(content=f"description {len(self.prompts)}")
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class WordOverlapScorer:
    """Counts shared words: a predictable replacement for the semantic model."""

    def score(self, query, documents):
        words = set(query.lower().split())
        return np.array([1.0 + len(words & set(d.lower().split())) for d in documents])


class WordEmbedder(WordOverlapScorer):
    """Texts with the same words get similar embeddings."""

    def __init__(self):
        self.embedded = []

    def _embed(self, text):
        vector = np.full(256, 1e-3, dtype=np.float32)
        for word in text.lower().split():
            vector[zlib.crc32(word.encode()) % 256] += 1
        return vector / np.linalg.norm(vector)

    def embed_queries(self, texts):
        return np.stack([self._embed(text) for text in texts])

    def embed_documents(self, texts):
        self.embedded += texts
        return [self._embed(text)[None] for text in texts]

    def part_spans(self, text):
        return [(0, len(text))]

    def query_end(self, text):
        return len(text)


class PartEmbedder(WordEmbedder):
    """Reads a resume in parts of a fixed number of characters."""

    SIZE = 200

    def part_spans(self, text):
        return [(at, min(at + self.SIZE, len(text))) for at in range(0, len(text), self.SIZE)]

    def embed_documents(self, texts):
        self.embedded += texts
        return [
            np.stack([self._embed(text[a:b]) for a, b in self.part_spans(text)]) for text in texts
        ]


def hang(name, content):
    """Stands in for a parser that never returns. Runs in another process."""
    time.sleep(60)


class TinyEncoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = nn.Embedding(20, 4)

    def forward(self, ids, mask):
        return SimpleNamespace(pooler_output=self.embedding(ids).mean(dim=1))
