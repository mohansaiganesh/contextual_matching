"""Turns files that were added to a pool into text and embeddings, in the background."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from .documents import DocumentError
from .pool_index import PoolIndexes
from .reader import DocumentReader
from .store import PoolStore
from .worker import ModelWorker

log = logging.getLogger(__name__)

READ_BATCH = 32
# Sorted by length and then embedded in batches of about 30 parts. A waiting ranking goes between.
EMBED_WINDOW = 256
EMBED_BATCH = 8
# A slower computer gets smaller batches, so that a ranking still does not wait for long.
SLOW_BATCH_SECONDS = 0.5
# How often to look for work from other programs and for expired pools.
IDLE_SECONDS = 60
RETRY_SECONDS = 5


class Ingestor:
    """Two threads: one reads files, one embeds texts.

    What is left to do is stored in the database, so a restart continues where it stopped.
    """

    def __init__(
        self,
        store: PoolStore,
        reader: DocumentReader,
        worker: ModelWorker,
        indexes: PoolIndexes,
        model_id: Callable[[], str | None],
    ) -> None:
        self._store = store
        self._reader = reader
        self._worker = worker
        self._indexes = indexes
        self._model_id = model_id
        self._stopping = threading.Event()
        self._files_added = threading.Event()
        self._texts_added = threading.Event()
        self._threads: list[threading.Thread] = []
        self._batch = EMBED_BATCH

    def start(self) -> None:
        for name, step, added in (
            ("read", self.read_next, self._files_added),
            ("embed", self.embed_next, self._texts_added),
        ):
            thread = threading.Thread(target=self._loop, args=(step, added), name=name, daemon=True)
            thread.start()
            self._threads.append(thread)

    def wake(self) -> None:
        """Files were added."""
        self._files_added.set()

    def close(self) -> None:
        """Ask the threads to stop. Close the reader and worker next, which ends waiting calls."""
        self._stopping.set()
        self._files_added.set()
        self._texts_added.set()

    def join(self) -> None:
        for thread in self._threads:
            thread.join(timeout=10)

    def _loop(self, step: Callable[[], bool], added: threading.Event) -> None:
        while not self._stopping.is_set():
            added.clear()
            try:
                if step():
                    continue
                wait = IDLE_SECONDS
            except Exception as error:
                if self._stopping.is_set():
                    return
                # Without the message or traceback, which could hold resume text.
                log.error("Adding resumes failed (%s), trying again soon", type(error).__name__)
                wait = RETRY_SECONDS
            added.wait(wait)

    def read_next(self) -> bool:
        """Read some files. Returns whether there were any."""
        files = self._store.unread(READ_BATCH)
        if not files:
            self._indexes.refresh_used(now=True)
            self._store.delete_expired()
            return False
        texts = self._reader.read_all([(name, content) for _, name, content in files])
        if self._stopping.is_set():
            return False  # stopping also ends the reading, which is no fault of the files
        results = []
        for (resume_id, name, _), text in zip(files, texts, strict=True):
            if isinstance(text, DocumentError):
                results.append((resume_id, None, str(text).removeprefix(f"{name}: ")))
            else:
                results.append((resume_id, text, None))
        self._store.save_texts(results)
        if self._model_id() is None:  # nothing to embed, so these can be ranked by keywords now
            self._indexes.refresh_used()
        self._texts_added.set()
        return True

    def embed_next(self) -> bool:
        """Embed some texts. Returns whether there were any."""
        model_id = self._model_id()
        resumes = self._store.unembedded(model_id, EMBED_WINDOW) if model_id else []
        resumes.sort(key=lambda resume: len(resume[1]))
        done = 0
        while done < len(resumes):
            batch = resumes[done : done + self._batch]
            done += len(batch)
            started = time.perf_counter()
            vectors = self._worker.embed_documents([text for _, text in batch])
            self._fit_batch(time.perf_counter() - started)
            ids = [resume_id for resume_id, _ in batch]
            self._store.save_vectors(model_id, list(zip(ids, vectors, strict=True)))
            self._indexes.refresh_used(now=done >= len(resumes))
        return bool(resumes)

    def _fit_batch(self, seconds: float) -> None:
        if seconds > SLOW_BATCH_SECONDS:
            self._batch = max(1, self._batch // 2)
        elif seconds < SLOW_BATCH_SECONDS / 4:
            self._batch = min(EMBED_BATCH, self._batch * 2)
