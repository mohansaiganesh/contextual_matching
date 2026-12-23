"""Small stand-ins so that tests need no GPU, network or downloaded model."""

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


class TinyEncoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = nn.Embedding(20, 4)

    def forward(self, ids, mask):
        return SimpleNamespace(pooler_output=self.embedding(ids).mean(dim=1))
