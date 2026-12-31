"""Which words and sentences of a resume its scores come from."""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

# Versions of a resume that are compared, and the share of its sentences that each one keeps. On
# the made-up resumes, two runs with other random numbers agree well (correlation 0.87).
SAMPLES = 256
MIN_SAMPLES = 64
KEEP = 0.75
# On a slow computer, fewer versions have to do, in smaller batches so that rankings can go between.
MAX_SECONDS = 8.0
BATCH = 32
SLOW_BATCH_SECONDS = 0.5
MAX_MARKED = 6
# Sentences with at least this share of the strongest effect are marked, or marked strongly.
WEAK_EFFECT = 0.25
STRONG_EFFECT = 0.6

# A line break, or the space after a sentence. PDF files also break long lines inside a sentence:
# such a line has no punctuation at its end, and the next one goes on in lower case.
_BREAK = re.compile(
    r"\s*\n\s*(?![\sa-z])"
    r"|(?<![^\n]{39}[^\n.!?:;])\s*\n\s*(?=[a-z])"
    r"|(?<=[.!?])\s+(?=[A-Z])"
)


@dataclass(frozen=True)
class MatchedWord:
    # As the job description spells it, without the punctuation around it.
    word: str
    # Of the keyword score of the resume. The shares of all its words add up to 1.
    share: float


@dataclass(frozen=True)
class Passage:
    text: str
    # 1 or 2 if the passage raises the meaning score, else 0.
    strength: int
    # For a marked passage, the position of the passage of the job description closest to it.
    match: int | None = None


@dataclass(frozen=True)
class Explanation:
    # The job description. Joined, its passages are the text that was sent.
    job: list[str]
    # The resume. The same is true of the texts of its passages.
    passages: list[Passage]


def matched_words(contributions: dict[str, float], spelled: dict[str, str]) -> list[MatchedWord]:
    """The words behind a keyword score, strongest first. ``spelled`` says how to show them."""
    # On very small sets a word can count against a resume. It gets no share.
    total = sum(value for value in contributions.values() if value > 0) or 1.0
    ordered = sorted(contributions.items(), key=lambda item: -item[1])
    return [MatchedWord(spelled[word], max(0.0, value) / total) for word, value in ordered]


def split_passages(text: str) -> list[str]:
    """Lines and sentences, with the space after them. Joined, they are ``text`` again."""
    cuts = [0, *(match.end() for match in _BREAK.finditer(text)), len(text)]
    return [text[a:b] for a, b in zip(cuts, cuts[1:], strict=False) if b > a]


def passage_effects(
    pieces: Sequence[str],
    compare: Callable[[list[str]], np.ndarray],
    seconds: float = MAX_SECONDS,
    seed: int = 0,
) -> np.ndarray:
    """How much each piece raises the similarity of the text they form.

    Leaves out random pieces many times and fits how the similarity depends on them. That is much
    steadier than leaving out one piece at a time. A piece that does not raise it in both halves of
    the attempts gets 0. ``compare`` gives one similarity per text.
    """
    if len(pieces) < 2:
        return np.zeros(len(pieces))
    rng = np.random.default_rng(seed)
    kept = rng.random((SAMPLES, len(pieces))) < KEEP
    found = np.zeros(0)
    batch = BATCH // 4
    end = time.monotonic() + seconds
    while len(found) < (SAMPLES if time.monotonic() < end else MIN_SAMPLES):
        texts = [
            " ".join(piece for piece, keep in zip(pieces, row, strict=True) if keep)
            for row in kept[len(found) :][:batch]
        ]
        started = time.monotonic()
        found = np.concatenate([found, compare(texts)])
        taken = time.monotonic() - started
        if taken > SLOW_BATCH_SECONDS:
            batch = max(1, batch // 2)
        elif taken < SLOW_BATCH_SECONDS / 4:
            batch = min(BATCH, batch * 2)
    kept = kept[: len(found)]
    halves = [_fit(kept[half::2], found[half::2]) for half in (0, 1)]
    steady = (halves[0] > 0) & (halves[1] > 0)
    return np.where(steady, _fit(kept, found), 0).clip(0)


def _fit(kept: np.ndarray, similarities: np.ndarray) -> np.ndarray:
    """Ridge regression: the effect of each piece, with an intercept that is not held back."""
    count = kept.shape[1]
    columns = np.column_stack([kept.astype(float), np.ones(len(kept))])
    penalty = np.diag([1.0] * count + [0.0])
    return np.linalg.solve(columns.T @ columns + penalty, columns.T @ similarities)[:count]


def strengths(effects: np.ndarray) -> list[int]:
    """2 for the strongest pieces, 1 for others worth marking and 0 for the rest."""
    best = effects.max(initial=0)
    marked = [0] * len(effects)
    if best > 0:
        for index in np.argsort(-effects, kind="stable")[:MAX_MARKED]:
            if effects[index] >= WEAK_EFFECT * best:
                marked[index] = 2 if effects[index] >= STRONG_EFFECT * best else 1
    return marked


def can_match(pieces: Sequence[str], end: int) -> list[int]:
    """The passages of a job description that a sentence can belong to.

    Leaves out headings, and all that lies after ``end``, where the model stops reading.
    """
    starts = np.cumsum([0, *(len(piece) for piece in pieces)])
    return [
        at
        for at, piece in enumerate(pieces)
        if starts[at] < end and any(map(str.isalnum, piece)) and not piece.rstrip().endswith(":")
    ]


def closest(sentences: np.ndarray, job: np.ndarray) -> list[int]:
    """For each sentence of a resume, the row of the most similar one of the job description.

    The model was trained on whole texts, and is right for about half of such single sentences:
    see ``scripts/check_links.py``.
    """
    return (sentences @ job.T).argmax(axis=1).tolist()
