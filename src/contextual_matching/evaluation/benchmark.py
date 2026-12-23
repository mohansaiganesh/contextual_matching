"""Run ranking methods over a labelled query set."""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass

from tqdm import tqdm

from ..config import TOP_K
from ..retrieval.base import Scorer, rank_indices
from .metrics import average_precision, ndcg, precision, reciprocal_rank


@dataclass(frozen=True)
class Result:
    correct: int
    retrieved: int
    accuracy: float
    mrr: float
    map: float
    map_all_relevant: float
    ndcg: float

    def as_dict(self) -> dict:
        return asdict(self)


def evaluate(
    scorer: Scorer,
    queries: list[dict],
    top_k: int = TOP_K,
    seed: int = 42,
    description: str | None = None,
) -> Result:
    """Rank each query's pool of matching and non-matching resumes and average the metrics."""
    if not queries:
        raise ValueError("The query set is empty")
    rng = random.Random(seed)
    correct = retrieved = 0
    rows = []
    for query in tqdm(queries, desc=description, unit="query", disable=description is None):
        pool = [(text, 1) for text in query["pos"]] + [(text, 0) for text in query["neg"]]
        # Shuffled so that tied scores cannot favour the matching resumes, which come first.
        rng.shuffle(pool)
        scores = scorer.score(query["description"], [text for text, _ in pool])
        relevance = [pool[index][1] for index in rank_indices(scores)[:top_k]]
        positives = len(query["pos"])
        correct += sum(relevance)
        retrieved += len(relevance)
        rows.append(
            (
                precision(relevance),
                reciprocal_rank(relevance),
                average_precision(relevance),
                average_precision(relevance, positives),
                ndcg(relevance, positives),
            )
        )
    means = [sum(column) / len(rows) for column in zip(*rows, strict=True)]
    return Result(correct, retrieved, *means)


def format_table(results: dict[str, Result]) -> str:
    """Render results as a Markdown table."""
    lines = [
        "| Method | Accuracy | MRR | MAP | MAP (all relevant) | NDCG |",
        "|---|---|---|---|---|---|",
    ]
    for name, r in results.items():
        lines.append(
            f"| {name} | {r.accuracy:.1%} ({r.correct}/{r.retrieved}) | {r.mrr:.4f} "
            f"| {r.map:.4f} | {r.map_all_relevant:.4f} | {r.ndcg:.4f} |"
        )
    return "\n".join(lines)
