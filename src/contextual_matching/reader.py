"""Read uploaded files in separate processes, so that a broken one cannot stop the server."""

from __future__ import annotations

import multiprocessing
import os
import threading
from collections.abc import Sequence
from concurrent.futures import TimeoutError as ReadTimeoutError
from pathlib import Path

from .documents import DocumentError, read_text

READ_SECONDS = 20
# About 50 times a long resume. More would slow down every ranking of its pool.
MAX_TEXT_CHARS = 200_000


class DocumentReader:
    """Gives the text of files. A file that takes too long is stopped, together with its process."""

    def __init__(self, processes: int | None = None, seconds: float = READ_SECONDS) -> None:
        self._processes = processes or min(4, max(1, (os.cpu_count() or 2) // 2))
        self._seconds = seconds
        self._pool = None
        self._lock = threading.Lock()

    def read(self, name: str, content: bytes) -> str:
        """The text with its line breaks. Raises DocumentError if there is none."""
        text = self.read_all([(name, content)])[0]
        if isinstance(text, DocumentError):
            raise text
        return text

    def read_all(self, files: Sequence[tuple[str, bytes]]) -> list[str | DocumentError]:
        """The text of every file, or why it cannot be used."""
        waiting = [self._start(name, content) for name, content in files]
        return [
            self._finish(name, result) for (name, _), result in zip(files, waiting, strict=True)
        ]

    def close(self) -> None:
        with self._lock:
            if self._pool:
                self._pool.stop()
                self._pool.join()
                self._pool = None

    def _start(self, name: str, content: bytes):
        # Text needs no parser, and files of an unsupported type fail at once.
        if Path(name).suffix.lower() not in (".pdf", ".docx"):
            return lambda: read_text(name, content)
        with self._lock:
            if self._pool is None:
                from pebble import ProcessPool

                # A forked copy of a process that uses the GPU does not work, so always start fresh.
                self._pool = ProcessPool(
                    self._processes,
                    max_tasks=1000,
                    context=multiprocessing.get_context("spawn"),
                )
            return self._pool.schedule(read_text, [name, content], timeout=self._seconds).result

    def _finish(self, name: str, result) -> str | DocumentError:
        try:
            text = result()
        except DocumentError as error:
            return error
        except ReadTimeoutError:
            return DocumentError(f"{name}: reading the file took too long.")
        except Exception:  # the process died, for example because it ran out of memory
            return DocumentError(f"{name}: the file could not be read.")
        if len(text) > MAX_TEXT_CHARS:
            return DocumentError(f"{name}: too much text for a resume.")
        return text
