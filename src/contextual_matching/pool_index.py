"""Saved pools in memory, ready to be compared with a job description."""

from __future__ import annotations

import contextlib
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field

import numpy as np

from .documents import clean_text
from .retrieval.base import combine_parts
from .retrieval.bm25 import KeywordIndex
from .retrieval.filters import Keyword, find, normal
from .retrieval.words import plain_words
from .store import IndexedResume, PoolNotFoundError, PoolStore

# While resumes are being added, a pool in use is brought up to date at most this often.
REFRESH_SECONDS = 2.0
# Keywords whose resumes are remembered, so that the next page of a ranking is quick.
KEPT_KEYWORDS = 256


@dataclass(frozen=True)
class PoolIndex:
    """The ready resumes of one pool at one moment. Never changes, so rankings can share it."""

    version: int
    ids: list[int]
    names: list[str]
    sizes: list[int]
    keywords: KeywordIndex
    # One row per part of a resume, and the row where each resume starts.
    vectors: np.ndarray | None
    starts: np.ndarray
    # The text of each resume as filters read it.
    texts: list[str]
    _found: dict[Keyword, np.ndarray] = field(default_factory=dict, compare=False, repr=False)

    @classmethod
    def build(cls, version: int, resumes: list[IndexedResume]) -> PoolIndex:
        return cls(
            version, [], [], [], KeywordIndex([], plain_words), None, np.zeros(0, int), []
        ).extended(version, resumes)

    def extended(self, version: int, resumes: list[IndexedResume]) -> PoolIndex:
        vectors, starts = self.vectors, self.starts
        parts = [resume.vectors for resume in resumes if resume.vectors is not None]
        if parts:
            first = 0 if vectors is None else len(vectors)
            starts = np.concatenate(
                [starts, first + np.cumsum([0] + [len(part) for part in parts[:-1]])]
            )
            vectors = np.concatenate(parts if vectors is None else [vectors, *parts])
        return PoolIndex(
            version,
            self.ids + [resume.id for resume in resumes],
            self.names + [resume.name for resume in resumes],
            self.sizes + [resume.size for resume in resumes],
            self.keywords.extended([clean_text(resume.text) for resume in resumes]),
            vectors,
            starts,
            self.texts + [normal(resume.text) for resume in resumes],
        )

    def __len__(self) -> int:
        return len(self.ids)

    def similarity(self, question: np.ndarray) -> np.ndarray:
        """One score per resume for an embedded job description."""
        return combine_parts(self.vectors @ question, self.starts)

    def has(self, keyword: Keyword) -> np.ndarray:
        """For each resume, whether it has the keyword. Remembered, as the texts never change."""
        found = self._found.get(keyword)
        if found is None:
            found = find(keyword, self.texts)
            if len(self._found) >= KEPT_KEYWORDS:
                self._found.clear()
            self._found[keyword] = found
        return found


@dataclass
class _Entry:
    index: PoolIndex | None = None
    refreshed: float = 0.0
    lock: threading.Lock = field(default_factory=threading.Lock)


class PoolIndexes:
    """Loads pools when they are ranked and keeps the ones used last."""

    def __init__(self, store: PoolStore, max_pools: int = 8) -> None:
        self._store = store
        self._max_pools = max_pools
        self._entries: OrderedDict[tuple[str, str | None], _Entry] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, pool_id: str, model_id: str | None) -> PoolIndex:
        """The current state of a pool.

        While resumes are being added it can be up to ``REFRESH_SECONDS`` old.
        """
        key = (pool_id, model_id)
        try:
            version = self._store.version(pool_id)
        except PoolNotFoundError:
            self.drop(pool_id)
            raise
        with self._lock:
            entry = self._entries.setdefault(key, _Entry())
            self._entries.move_to_end(key)
            while len(self._entries) > self._max_pools:
                self._entries.popitem(last=False)
        index = entry.index
        if index and (index.version == version or self._is_recent(entry)):
            return index
        return self._refresh(entry, *key, version)

    def preload(self, pool_ids: list[str], model_id: str | None) -> None:
        """Load as many of these pools as are kept in memory."""
        for pool_id in pool_ids[: self._max_pools]:
            with contextlib.suppress(PoolNotFoundError):  # deleted a moment ago
                self.get(pool_id, model_id)

    def refresh_used(self, now: bool = False) -> None:
        """Bring loaded pools up to date, so that the next ranking does not have to.

        With ``now``, also those that were updated a moment ago.
        """
        with self._lock:
            entries = list(self._entries.items())
        for (pool_id, model_id), entry in entries:
            if entry.index is None or (self._is_recent(entry) and not now):
                continue
            try:
                self._refresh(entry, pool_id, model_id, self._store.version(pool_id))
            except PoolNotFoundError:
                self.drop(pool_id)

    def drop(self, pool_id: str) -> None:
        with self._lock:
            for key in [key for key in self._entries if key[0] == pool_id]:
                del self._entries[key]

    def _is_recent(self, entry: _Entry) -> bool:
        return time.monotonic() - entry.refreshed < REFRESH_SECONDS

    def _refresh(
        self, entry: _Entry, pool_id: str, model_id: str | None, version: int
    ) -> PoolIndex:
        # Only the first ranking of a pool waits for it to load. Later ones use what is there,
        # unless that is an empty pool.
        if not entry.lock.acquire(blocking=not entry.index):
            return entry.index
        try:
            index = entry.index
            if index and index.version >= version:
                return index
            known = index.ids if index else []
            version, ids, resumes = self._store.snapshot(pool_id, model_id, known)
            if index and ids.issuperset(known):
                index = index.extended(version, resumes)
            else:  # new, or a resume was deleted
                if index:
                    version, ids, resumes = self._store.snapshot(pool_id, model_id)
                index = PoolIndex.build(version, resumes)
            entry.index = index
            entry.refreshed = time.monotonic()
            return index
        finally:
            entry.lock.release()
