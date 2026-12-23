"""The interface every ranking method implements."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

import numpy as np


class Scorer(Protocol):
    def score(self, query: str, documents: Sequence[str]) -> np.ndarray:
        """Return one score per document; higher means a better match."""
        ...


def rank_indices(scores: np.ndarray) -> np.ndarray:
    """Document positions from best to worst. Ties keep their original order."""
    return np.argsort(-np.asarray(scores), kind="stable")
