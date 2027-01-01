"""Ranking service shared by the command line and the web API."""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .config import (
    DENSE_WEIGHT,
    FINETUNED_MODEL_DIR,
    WEAK_MATCH_MIN_WORDS,
    WEAK_MATCH_SIMILARITY,
    WHOLE_DENSE_WEIGHT,
    is_model_dir,
    model_fingerprint,
)
from .documents import clean_text
from .ingest import Ingestor
from .pool_index import PoolIndexes
from .reader import DocumentReader
from .retrieval.base import Scorer, rank_indices
from .retrieval.bm25 import BM25Scorer, KeywordIndex
from .retrieval.explain import (
    MAX_SECONDS,
    Explanation,
    JobPassage,
    MatchedWord,
    Passage,
    can_be_found,
    can_match,
    matched_words,
    nearest,
    passage_effects,
    shares,
    split_passages,
)
from .retrieval.filters import Check, Filters, Matches, find, normal
from .retrieval.hybrid import HybridScorer, scale_by_max
from .retrieval.words import plain_words, spellings
from .store import Pool, PoolStore
from .worker import BusyError, ModelWorker

log = logging.getLogger(__name__)

METHODS = ("hybrid", "dense", "bm25")
# The scores a saved pool can be ordered by.
ORDERS = ("score", "keyword_score", "semantic_score")
# With fewer documents, BM25 cannot tell which words are distinctive.
MIN_BM25_DOCUMENTS = 3
# Embedded job descriptions that are kept, so that the next page of a ranking is quick.
KEPT_QUERIES = 256
# The same for resumes that were explained, and how many are explained at the same time.
KEPT_EXPLANATIONS = 256
MAX_EXPLAINING = 2
# Single sentences that are embedded together. Rankings can go between.
SENTENCE_BATCH = 32

NO_MODEL = "The semantic model is not installed, so this ranking uses keywords only."
FEW_RESUMES = f"Keyword matching needs at least {MIN_BM25_DOCUMENTS} resumes to be meaningful."
WEAK_MATCH = (
    "None of these resumes seems to come from the field of this job. "
    "Even the best one is only loosely related to it."
)


def _is_weak(query: str, similarity: np.ndarray | None) -> bool:
    """Whether even the best resume is far from the job. Only long enough texts can tell."""
    if similarity is None or len(query.split()) < WEAK_MATCH_MIN_WORDS:
        return False
    return bool(similarity.max() < WEAK_MATCH_SIMILARITY)


@dataclass(frozen=True)
class RankedResume:
    rank: int
    name: str
    score: float
    keyword_score: float | None
    semantic_score: float | None
    # What the keyword score comes from, strongest first.
    words: list[MatchedWord] = field(default_factory=list)
    # How it compares with the filters. None without any.
    check: Check | None = None
    # Only for resumes in a saved pool.
    id: int | None = None
    size: int | None = None


@dataclass(frozen=True)
class Ranking:
    method: str
    results: list[RankedResume]
    notices: list[str] = field(default_factory=list)
    # How many resumes are in this list. For a pool, ``results`` is only one page of them.
    total: int = 0
    # How many were ranked too, but are on the other side of the filters.
    hidden: int = 0
    # Milliseconds per step, for logs.
    timings: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class _Scores:
    combined: np.ndarray
    keyword: np.ndarray | None
    semantic: np.ndarray | None

    def results(
        self, order: str, limit: int | None, offset: int, wanted: np.ndarray | None = None
    ) -> Iterator[tuple[int, int]]:
        """``(rank, position of the resume)`` from best to worst, of the ``wanted`` resumes."""
        chosen = {
            "score": self.combined,
            "keyword_score": self.keyword,
            "semantic_score": self.semantic,
        }[order]
        if chosen is None:
            chosen = self.combined
        end = None if limit is None else offset + limit
        ranked = rank_indices(chosen)
        if wanted is not None:
            ranked = ranked[wanted[ranked]]
        return enumerate(ranked[offset:end].tolist(), start=offset + 1)


def _load_dense_scorer(model_dir: Path, whole: bool = False) -> Scorer:
    from .models.biencoder import BiEncoder, default_device, load_tokenizers
    from .retrieval.dense import DenseScorer

    model = BiEncoder.load(model_dir).to(default_device())
    return DenseScorer(model, load_tokenizers(), whole=whole)


class RankingService:
    """Ranks resumes, loading the semantic model on first use.

    All scores are scaled so the best resume in the set gets 1. They compare resumes within one
    set and are not a percentage match.

    ``rank`` works on texts that are passed in and stores nothing. ``rank_pool`` works on resumes
    saved in ``pools_file``. Call ``start`` to read and embed new ones in the background.

    With ``whole``, long resumes are embedded in full and not only from their start. See
    ``DenseScorer``.
    """

    def __init__(
        self,
        model_dir: str | Path = FINETUNED_MODEL_DIR,
        load_dense: Callable[[Path], Scorer] | None = None,
        pools_file: str | Path | None = None,
        whole: bool = True,
        reader: DocumentReader | None = None,
    ) -> None:
        self.model_dir = Path(model_dir)
        self.whole = whole
        self._load_dense = load_dense or (lambda path: _load_dense_scorer(path, whole))
        self._weight = WHOLE_DENSE_WEIGHT if whole else DENSE_WEIGHT
        self.worker = ModelWorker(lambda: self._load_dense(self.model_dir))
        self.reader = reader or DocumentReader()
        self._model_id: str | None = None
        self._queries: OrderedDict[bytes, np.ndarray] = OrderedDict()
        # Holds the numbers of each job passage and of each resume passage, and no text.
        self._explained: OrderedDict[bytes, tuple[list[tuple], list[tuple]]] = OrderedDict()
        self._explaining = threading.BoundedSemaphore(MAX_EXPLAINING)
        self._lock = threading.Lock()
        self._store = self._indexes = self._ingestor = None
        if pools_file:
            self._store = PoolStore(pools_file)
            self._indexes = PoolIndexes(self._store)
            self._ingestor = Ingestor(
                self._store, self.reader, self.worker, self._indexes, self.model_id
            )

    @property
    def model_available(self) -> bool:
        return is_model_dir(self.model_dir)

    def model_id(self) -> str | None:
        """Identifies the embeddings this service makes, or None without a model."""
        if self._model_id is None and self.model_available:
            self._model_id = model_fingerprint(self.model_dir) + ("-whole" if self.whole else "")
        return self._model_id

    @property
    def store(self) -> PoolStore:
        if self._store is None:
            raise RuntimeError("Saved pools are turned off.")
        return self._store

    @property
    def ready(self) -> bool:
        """Whether a ranking can start without loading the model first."""
        return self.worker.loaded or not self.model_available

    def start(self) -> None:
        """Load the model, and read and embed resumes that are added to pools."""
        if self._ingestor:
            self._ingestor.start()
        threading.Thread(target=self._warm_up, name="warm-up", daemon=True).start()

    def _warm_up(self) -> None:
        """Load what the first ranking would otherwise wait for."""
        try:
            if self._indexes:
                self._indexes.preload([pool.id for pool in self.pools()], self.model_id())
            if self.model_available:
                self.worker.embed_query("warm up")
        except Exception as error:
            log.error("Preparing the first ranking failed: %s", error)

    def close(self) -> None:
        if self._ingestor:
            self._ingestor.close()
        self.reader.close()
        self.worker.close()
        if self._ingestor:
            self._ingestor.join()
        if self._store:
            self._store.close()

    def rank(
        self,
        job_description: str,
        resumes: Sequence[tuple[str, str]],
        method: str = "hybrid",
        filters: Filters | None = None,
    ) -> Ranking:
        """Rank ``(name, text)`` resumes. Uses keywords alone when no model is installed.

        ``filters`` leave resumes out of the results. The scores stay as they are without them.
        """
        query, method, notices = self._check(job_description, method, len(resumes))
        timer = _Timer()
        documents = [clean_text(text) for _, text in resumes]
        keyword = similarity = keywords = None
        if method != "dense":
            with timer("keywords"):
                keywords = KeywordIndex(documents, plain_words)
                keyword = keywords.score(query)
        if method != "bm25":
            with timer("model"):
                similarity = self.worker.score(query, documents)
        if _is_weak(query, similarity):
            notices.append(WEAK_MATCH)
        scores = self._scale(keyword, similarity)
        matches = _match(documents, filters) if filters else None
        rows = list(scores.results("score", None, 0, matches and matches.shown))
        words = _words(keywords, query, rows)
        results = [
            RankedResume(
                rank, resumes[at][0], *_values(scores, at), found, matches and matches.check(at)
            )
            for (rank, at), found in zip(rows, words, strict=True)
        ]
        hidden = len(resumes) - len(results)
        return Ranking(method, results, notices, len(results), hidden, timer.steps)

    def check(self, texts: Sequence[str], filters: Filters) -> list[Check]:
        """Compare each text with the filters, without ranking them."""
        matches = _match(texts, filters)
        return [matches.check(at) for at in range(len(texts))]

    # Saved pools

    def pools(self) -> list[Pool]:
        return self.store.pools(self.model_id())

    def pool(self, pool_id: str) -> Pool:
        return self.store.pool(pool_id, self.model_id())

    def add_files(self, pool_id: str, files: Sequence[tuple[str, bytes]]) -> int:
        """Save files to be read and embedded in the background. Returns how many are new."""
        added = self.store.add_files(pool_id, files)
        self._ingestor.wake()
        return added

    def delete_pool(self, pool_id: str) -> None:
        self.store.delete_pool(pool_id)
        self._indexes.drop(pool_id)

    def delete_resume(self, pool_id: str, resume_id: int) -> None:
        self.store.delete_resume(pool_id, resume_id)
        self._indexes.drop(pool_id)

    def rank_pool(
        self,
        pool_id: str,
        job_description: str,
        method: str = "hybrid",
        order: str = "score",
        limit: int = 50,
        offset: int = 0,
        filters: Filters | None = None,
        hidden: bool = False,
    ) -> Ranking:
        """Rank a saved pool and return one page. Scores are scaled over the whole pool.

        ``filters`` decide which resumes are in the list. With ``hidden``, it has the others.
        """
        if order not in ORDERS:
            raise ValueError(f"Unknown order {order!r}. Choose from {', '.join(ORDERS)}.")
        if limit < 1 or offset < 0:
            raise ValueError("The limit must be at least 1 and the offset at least 0.")
        timer = _Timer()
        with timer("index"):
            index = self._indexes.get(pool_id, self.model_id())
        if not len(index) and self.pool(pool_id).waiting:
            raise ValueError("The resumes in this pool are still being read. Try again shortly.")
        query, method, notices = self._check(job_description, method, len(index))
        keyword = similarity = None
        if method != "bm25":
            with timer("model"):
                question = self._embed_query(query)
            with timer("compare"):
                similarity = index.similarity(question)
        if method != "dense":
            with timer("keywords"):
                keyword = index.keywords.score(query)
        if _is_weak(query, similarity):
            notices.append(WEAK_MATCH)
        scores = self._scale(keyword, similarity)
        matches = wanted = None
        total = len(index)
        if filters:
            with timer("filters"):
                matches = Matches(filters, len(index), index.has)
            wanted = ~matches.shown if hidden else matches.shown
            total = int(wanted.sum())
        rows = list(scores.results(order, limit, offset, wanted))
        words = _words(None if keyword is None else index.keywords, query, rows)
        results = [
            RankedResume(
                rank,
                index.names[at],
                *_values(scores, at),
                found,
                matches and matches.check(at),
                index.ids[at],
                index.sizes[at],
            )
            for (rank, at), found in zip(rows, words, strict=True)
        ]
        return Ranking(method, results, notices, total, len(index) - total, timer.steps)

    def explain(self, job_description: str, text: str) -> Explanation:
        """The job description and the resume in passages: how much those of the resume raise its
        meaning score, and which of them is closest to each passage of the job description.

        Without a model, no passage has an effect or a link.
        """
        query = clean_text(job_description)
        if not query:
            raise ValueError("The job description is empty.")
        job, pieces = split_passages(job_description), split_passages(text)
        if not self.model_available:
            return Explanation(
                [JobPassage(piece) for piece in job], [Passage(piece, 0) for piece in pieces]
            )
        # Line breaks do not change the score, but they decide where the job description is split.
        key = hashlib.sha256(repr((job_description, text)).encode("utf-8", "replace")).digest()
        with self._lock:
            kept = self._explained.get(key)
            if kept is not None:
                self._explained.move_to_end(key)
        if kept is None:
            if not self._explaining.acquire(blocking=False):
                raise BusyError("Other resumes are being explained. Try again in a moment.")
            try:
                effects = shares(self._effects(query, text, pieces))
                kept = self._links(job, pieces), effects
            finally:
                self._explaining.release()
            with self._lock:
                self._explained[key] = kept
                while len(self._explained) > KEPT_EXPLANATIONS:
                    self._explained.popitem(last=False)
        links, effects = kept
        return Explanation(
            [JobPassage(piece, *link) for piece, link in zip(job, links, strict=True)],
            [Passage(piece, effect) for piece, effect in zip(pieces, effects, strict=True)],
        )

    def _links(
        self, job: list[str], pieces: list[str]
    ) -> list[tuple[bool, int | None, float | None]]:
        """For each passage of the job, whether it was compared, the position of the closest piece,
        and how similar that one is."""
        links: list[tuple[bool, int | None, float | None]] = [(False, None, None)] * len(job)
        found = can_be_found(pieces)
        end = self.worker.in_background(lambda model: model.query_end("".join(job)))
        candidates = can_match(job, end)
        if not candidates or not found:
            return links
        questions = self._embed_sentences(
            [job[at] for at in candidates], lambda model, texts: model.embed_queries(texts)
        )
        sentences = self._embed_sentences(
            [pieces[at] for at in found],
            lambda model, texts: np.stack([parts[0] for parts in model.embed_documents(texts)]),
        )
        for at, (row, similarity) in zip(candidates, nearest(questions, sentences), strict=True):
            links[at] = (True, found[row], similarity)
        return links

    def _embed_sentences(self, pieces: list[str], embed: Callable) -> np.ndarray:
        """One row per piece, in small groups so that rankings can go between."""
        texts = [clean_text(piece) for piece in pieces]
        return np.concatenate(
            [
                self.worker.in_background(
                    lambda model, group=texts[start : start + SENTENCE_BATCH]: embed(model, group)
                )
                for start in range(0, len(texts), SENTENCE_BATCH)
            ]
        )

    def _effects(self, query: str, text: str, pieces: list[str]) -> np.ndarray:
        """How much each piece raises the similarity between the job description and the resume."""
        question = self._embed_query(query)
        vectors, spans = self.worker.in_background(
            lambda model: (model.embed_documents([text])[0], model.part_spans(text))
        )

        def compare(texts: list[str]) -> np.ndarray:
            parts = self.worker.in_background(lambda model: model.embed_documents(texts))
            return np.array([part[0] @ question for part in parts])

        ends = np.cumsum([len(piece) for piece in pieces])
        effects = np.zeros(len(pieces))
        # The score is the mean of the first and the best part, so no other part matters.
        used = [0, int(np.argmax(vectors @ question))]
        for number in set(used):
            start, end = spans[number]
            inside = [
                at
                for at, piece in enumerate(pieces)
                if ends[at] > start and ends[at] - len(piece) < end
            ]
            texts = [
                text[max(start, ends[at] - len(pieces[at])) : min(end, ends[at])] for at in inside
            ]
            share = used.count(number) / len(used)
            seconds = MAX_SECONDS / len(set(used))
            effects[inside] += share * passage_effects(texts, compare, seconds)
        return effects

    def _check(self, job_description: str, method: str, count: int) -> tuple[str, str, list[str]]:
        """The cleaned job description, the method that can be used, and notices about it."""
        if method not in METHODS:
            raise ValueError(f"Unknown method {method!r}. Choose from {', '.join(METHODS)}.")
        query = clean_text(job_description)
        if not query:
            raise ValueError("The job description is empty.")
        if not count:
            raise ValueError("Add at least one resume.")
        notices = []
        if method != "bm25" and not self.model_available:
            notices.append(NO_MODEL)
            method = "bm25"
        if method != "dense" and count < MIN_BM25_DOCUMENTS:
            notices.append(FEW_RESUMES)
        return query, method, notices

    def _scale(self, keyword: np.ndarray | None, similarity: np.ndarray | None) -> _Scores:
        keyword = None if keyword is None else scale_by_max(keyword)
        semantic = None if similarity is None else scale_by_max(similarity)
        if keyword is None or semantic is None:
            return _Scores(semantic if keyword is None else keyword, keyword, semantic)
        hybrid = HybridScorer(self.worker, BM25Scorer(), self._weight)
        return _Scores(scale_by_max(hybrid.combine(semantic, keyword)), keyword, semantic)

    def _embed_query(self, query: str) -> np.ndarray:
        key = hashlib.sha256(query.encode()).digest()
        with self._lock:
            if key in self._queries:
                self._queries.move_to_end(key)
                return self._queries[key]
        question = self.worker.embed_query(query)
        with self._lock:
            self._queries[key] = question
            while len(self._queries) > KEPT_QUERIES:
                self._queries.popitem(last=False)
        return question


class _Timer:
    def __init__(self) -> None:
        self.steps: dict[str, float] = {}

    @contextmanager
    def __call__(self, step: str) -> Iterator[None]:
        start = time.perf_counter()
        yield
        self.steps[step] = round((time.perf_counter() - start) * 1000, 1)


def _match(texts: Sequence[str], filters: Filters) -> Matches:
    texts = [normal(text) for text in texts]
    return Matches(filters, len(texts), lambda keyword: find(keyword, texts))


def _words(
    keywords: KeywordIndex | None, query: str, rows: list[tuple[int, int]]
) -> list[list[MatchedWord]]:
    """For each ``(rank, position)``, the words its keyword score comes from."""
    if keywords is None:
        return [[] for _ in rows]
    spelled = spellings(query)
    contributions = keywords.contributions(query, [at for _, at in rows])
    return [matched_words(found, spelled) for found in contributions]


def _values(scores: _Scores, index: int) -> tuple[float, float | None, float | None]:
    return (
        float(scores.combined[index]),
        None if scores.keyword is None else float(scores.keyword[index]),
        None if scores.semantic is None else float(scores.semantic[index]),
    )
