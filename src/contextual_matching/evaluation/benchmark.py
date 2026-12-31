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


def one_large_pool(queries: list[dict]) -> list[dict]:
    """The same job descriptions, each ranked against the resumes of all queries together.

    Relevant are the matching resumes of every query with the same label. The other resumes have no
    label of their own, so some that would fit count as wrong: compare methods with this, and do not
    read the share itself as an accuracy.
    """
    resumes = list(dict.fromkeys(text for query in queries for text in query["pos"] + query["neg"]))
    pools = []
    for query in queries:
        same = [other for other in queries if other["label"] == query["label"]]
        matching = {text for other in same for text in other["pos"]}
        pools.append({**query, "pool": resumes, "relevant": matching})
    return pools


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
        if "pool" in query:  # from one_large_pool
            texts, relevant = query["pool"], query["relevant"]
        else:
            relevant = set(query["pos"])
            texts = query["pos"] + query["neg"]
            # Shuffled so that tied scores cannot favour the matching resumes, which come first.
            rng.shuffle(texts)
        scores = scorer.score(query["description"], texts)
        relevance = [int(texts[index] in relevant) for index in rank_indices(scores)[:top_k]]
        positives = len(relevant)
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


def find_drops(results: dict[str, Result], baseline: dict[str, dict]) -> list[str]:
    """Which methods find fewer relevant resumes than in ``baseline``, a saved ``--output``."""
    problems = []
    for name, result in results.items():
        if name not in baseline:
            problems.append(f"{name} is not in the baseline")
        elif result.correct < baseline[name]["correct"]:
            problems.append(f"{name} fell from {baseline[name]['correct']} to {result.correct}")
    return problems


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
