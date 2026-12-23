"""Ranking metrics for a single query.

``relevance`` lists the top-k results from best to worst: 1 if relevant, 0 if not.
"""

from __future__ import annotations

import math
from collections.abc import Sequence


def precision(relevance: Sequence[int]) -> float:
    """Share of the results that are relevant. The project report calls this accuracy."""
    return sum(relevance) / len(relevance)


def average_precision(relevance: Sequence[int], total_relevant: int | None = None) -> float:
    """Mean of precision@i over the positions that hold a relevant result.

    By default this divides by the number of relevant results *retrieved*, as the original
    benchmark did, so finding one relevant resume at rank 1 and missing four still scores 1.0.
    Pass ``total_relevant`` for the standard definition, which counts missed results against it.
    """
    found, total = 0, 0.0
    for rank, relevant in enumerate(relevance, start=1):
        if relevant:
            found += 1
            total += found / rank
    denominator = found if total_relevant is None else min(total_relevant, len(relevance))
    return total / denominator if denominator else 0.0


def reciprocal_rank(relevance: Sequence[int]) -> float:
    """1 / position of the first relevant result, or 0 if there is none."""
    for rank, relevant in enumerate(relevance, start=1):
        if relevant:
            return 1 / rank
    return 0.0


def ndcg(relevance: Sequence[int], total_relevant: int) -> float:
    """Discounted gain relative to a ranking that lists every relevant result first."""
    gain = sum(rel / math.log2(rank + 1) for rank, rel in enumerate(relevance, start=1))
    ideal_hits = min(total_relevant, len(relevance))
    ideal = sum(1 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    return gain / ideal if ideal else 0.0
