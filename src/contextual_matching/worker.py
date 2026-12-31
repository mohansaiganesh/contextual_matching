"""The one thread that uses the semantic model, so that requests share the GPU in a fair order."""

from __future__ import annotations

import threading
from collections import deque
from collections.abc import Callable, Sequence
from concurrent.futures import Future
from dataclasses import dataclass, field

import numpy as np

# Job descriptions that are waiting at the same time are embedded together.
MAX_QUERY_BATCH = 16
# So that adding resumes also gets on while many people are ranking.
MAX_URGENT_IN_A_ROW = 4


class BusyError(RuntimeError):
    """Too many requests are waiting. The message is safe to show to the user."""


@dataclass
class _Job:
    run: Callable[[object], object] | None = None
    query: str | None = None
    result: Future = field(default_factory=Future)


class ModelWorker:
    """Runs one piece of model work at a time and loads the model for the first one.

    Someone waiting for a ranking goes before resumes that are being added to a pool. That work
    arrives in small batches and gets a turn after every few rankings, so neither waits for long.
    """

    def __init__(self, load: Callable[[], object], max_waiting: int = 64) -> None:
        self._load = load
        self._max_waiting = max_waiting
        self._model = None
        self._urgent: deque[_Job] = deque()
        self._background: deque[_Job] = deque()
        self._changed = threading.Condition()
        self._thread: threading.Thread | None = None
        self._closed = False
        self._urgent_in_a_row = 0

    @property
    def waiting(self) -> int:
        return len(self._urgent)

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def embed_query(self, text: str) -> np.ndarray:
        return self._submit(_Job(query=text), self._urgent)

    def score(self, query: str, documents: Sequence[str]) -> np.ndarray:
        """Score resumes that are not stored anywhere."""
        return self._submit(_Job(run=lambda model: model.score(query, documents)), self._urgent)

    def embed_documents(self, texts: Sequence[str]) -> list[np.ndarray]:
        """For resumes being added to a pool. Pass one batch at a time."""
        job = _Job(run=lambda model: model.embed_documents(texts))
        return self._submit(job, self._background)

    def in_background(self, run: Callable[[object], object]):
        """The result of ``run(model)``, which waiting rankings may overtake. Keep it short."""
        return self._submit(_Job(run=run), self._background)

    def close(self) -> None:
        """Finish the current work and refuse everything else."""
        with self._changed:
            self._closed = True
            for queue in (self._urgent, self._background):
                while queue:
                    queue.popleft().result.set_exception(RuntimeError("The server is stopping."))
            self._changed.notify_all()
            thread = self._thread
        if thread:
            thread.join()

    def _submit(self, job: _Job, queue: deque[_Job]):
        with self._changed:
            if self._closed:
                raise RuntimeError("The server is stopping.")
            if queue is self._urgent and len(queue) >= self._max_waiting:
                raise BusyError("Too many rankings are running. Try again in a moment.")
            queue.append(job)
            if self._thread is None:
                self._thread = threading.Thread(target=self._work, name="model", daemon=True)
                self._thread.start()
            self._changed.notify_all()
        return job.result.result()

    def _next(self) -> list[_Job]:
        """The next work: one job, or several job descriptions. Empty when closed."""
        with self._changed:
            while not (self._urgent or self._background or self._closed):
                self._changed.wait()
            if self._closed:
                return []
            passed_over = self._urgent_in_a_row >= MAX_URGENT_IN_A_ROW
            if self._background and (passed_over or not self._urgent):
                self._urgent_in_a_row = 0
                return [self._background.popleft()]
            self._urgent_in_a_row += 1
            jobs = [self._urgent.popleft()]
            while (
                jobs[0].query is not None
                and self._urgent
                and self._urgent[0].query is not None
                and len(jobs) < MAX_QUERY_BATCH
            ):
                jobs.append(self._urgent.popleft())
            return jobs

    def _work(self) -> None:
        while jobs := self._next():
            try:
                if self._model is None:
                    self._model = self._load()
                if jobs[0].query is None:
                    results = [jobs[0].run(self._model)]
                else:
                    results = self._model.embed_queries([job.query for job in jobs])
            except Exception as error:  # the thread has to survive for the next request
                for job in jobs:
                    job.result.set_exception(error)
            else:
                for job, result in zip(jobs, results, strict=True):
                    job.result.set_result(result)
