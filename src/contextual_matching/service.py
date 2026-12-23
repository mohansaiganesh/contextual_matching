"""Ranking service shared by the command line and the web API."""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .config import FINETUNED_MODEL_DIR, is_model_dir
from .documents import clean_text
from .retrieval.base import Scorer, rank_indices
from .retrieval.bm25 import BM25Scorer
from .retrieval.hybrid import HybridScorer, scale_by_max

METHODS = ("hybrid", "dense", "bm25")
# With fewer documents, BM25 cannot tell which words are distinctive.
MIN_BM25_DOCUMENTS = 3


@dataclass(frozen=True)
class RankedResume:
    rank: int
    name: str
    score: float
    keyword_score: float | None
    semantic_score: float | None


@dataclass(frozen=True)
class Ranking:
    method: str
    results: list[RankedResume]
    notices: list[str] = field(default_factory=list)


def _load_dense_scorer(model_dir: Path) -> Scorer:
    from .models.biencoder import BiEncoder, default_device, load_tokenizers
    from .retrieval.dense import DenseScorer

    return DenseScorer(BiEncoder.load(model_dir).to(default_device()), load_tokenizers())


class RankingService:
    """Ranks resumes, loading the semantic model on first use.

    All scores are scaled so the best resume in the set gets 1. They compare resumes within one
    request and are not a percentage match.
    """

    def __init__(
        self,
        model_dir: str | Path = FINETUNED_MODEL_DIR,
        load_dense: Callable[[Path], Scorer] = _load_dense_scorer,
    ) -> None:
        self.model_dir = Path(model_dir)
        self._load_dense = load_dense
        self._dense: Scorer | None = None
        self._lock = threading.Lock()

    @property
    def model_available(self) -> bool:
        return is_model_dir(self.model_dir)

    def rank(
        self, job_description: str, resumes: Sequence[tuple[str, str]], method: str = "hybrid"
    ) -> Ranking:
        """Rank ``(name, text)`` resumes. Uses keywords alone when no model is installed."""
        if method not in METHODS:
            raise ValueError(f"Unknown method {method!r}. Choose from {', '.join(METHODS)}.")
        query = clean_text(job_description)
        if not query:
            raise ValueError("The job description is empty.")
        if not resumes:
            raise ValueError("Add at least one resume.")

        notices = []
        if method != "bm25" and not self.model_available:
            notices.append(
                "The semantic model is not installed, so this ranking uses keywords only."
            )
            method = "bm25"
        if method != "dense" and len(resumes) < MIN_BM25_DOCUMENTS:
            notices.append(
                f"Keyword matching needs at least {MIN_BM25_DOCUMENTS} resumes to be meaningful."
            )

        documents = [clean_text(text) for _, text in resumes]
        keyword = semantic = None
        if method == "bm25":
            keyword = scale_by_max(BM25Scorer().score(query, documents))
            scores = keyword
        else:
            with self._lock:
                if self._dense is None:
                    self._dense = self._load_dense(self.model_dir)
                if method == "dense":
                    semantic = scale_by_max(self._dense.score(query, documents))
                    scores = semantic
                else:
                    hybrid = HybridScorer(self._dense, BM25Scorer())
                    semantic, keyword = hybrid.components(query, documents)
                    scores = scale_by_max(hybrid.combine(semantic, keyword))

        results = [
            RankedResume(
                rank=position,
                name=resumes[index][0],
                score=float(scores[index]),
                keyword_score=_at(keyword, index),
                semantic_score=_at(semantic, index),
            )
            for position, index in enumerate(rank_indices(scores), start=1)
        ]
        return Ranking(method, results, notices)


def _at(scores: np.ndarray | None, index: int) -> float | None:
    return None if scores is None else float(scores[index])
