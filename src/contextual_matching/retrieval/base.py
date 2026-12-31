"""The interface every ranking method implements."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

import numpy as np


class Scorer(Protocol):
    def score(self, query: str, documents: Sequence[str]) -> np.ndarray:
        """Return one score per document; higher means a better match."""
        ...


class Embedder(Protocol):
    """A semantic model whose resume embeddings can be stored and compared later."""

    def embed_queries(self, texts: Sequence[str]) -> np.ndarray:
        """One row of length 1 per job description."""
        ...

    def embed_documents(self, texts: Sequence[str]) -> list[np.ndarray]:
        """For every resume, one row of length 1 per part of it."""
        ...

    def part_spans(self, text: str) -> list[tuple[int, int]]:
        """Where each of these parts starts and ends in the text of one resume."""
        ...


def combine_parts(similarities: np.ndarray, starts: np.ndarray) -> np.ndarray:
    """One score per resume: the mean of its first and its best part.

    ``starts`` holds the position of each resume's first part. A resume with one part keeps its
    similarity.
    """
    return (similarities[starts] + np.maximum.reduceat(similarities, starts)) / 2


def rank_indices(scores: np.ndarray) -> np.ndarray:
    """Document positions from best to worst. Ties keep their original order."""
    return np.argsort(-np.asarray(scores), kind="stable")
