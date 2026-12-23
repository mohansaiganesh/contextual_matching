"""Read the resume corpus: one ``NNNNN.txt`` resume with a matching ``NNNNN.lab`` label file."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Resume:
    id: str
    text: str
    labels: tuple[str, ...]


def iter_resumes(corpus_dir: str | Path) -> Iterator[Resume]:
    """Yield labelled, non-empty resumes in file-name order."""
    corpus_dir = Path(corpus_dir)
    if not corpus_dir.is_dir():
        raise FileNotFoundError(f"Resume corpus not found at {corpus_dir}. See data/README.md.")
    for path in sorted(corpus_dir.glob("*.txt")):
        label_path = path.with_suffix(".lab")
        if not label_path.exists():
            continue
        # newline="" keeps line endings as they are, so texts stay comparable with saved datasets.
        with path.open(encoding="utf-8", errors="ignore", newline="") as file:
            text = file.read()
        raw_labels = label_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        labels = tuple(label.strip() for label in raw_labels if label.strip())
        if text.strip() and labels:
            yield Resume(path.stem, text, labels)
