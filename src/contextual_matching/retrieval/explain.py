"""Which words and sentences of a resume its scores come from."""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from ..config import CLEAR_MATCH_SIMILARITY

# Versions of a resume that are compared, and the share of its sentences that each one keeps. On
# the made-up resumes, two runs with other random numbers agree well (correlation 0.87).
SAMPLES = 256
MIN_SAMPLES = 64
KEEP = 0.75
# On a slow computer, fewer versions have to do, in smaller batches so that rankings can go between.
MAX_SECONDS = 8.0
BATCH = 32
SLOW_BATCH_SECONDS = 0.5
# The page marks at most so many sentences, those with at least this share of the strongest effect,
# and marks some strongly. These are the standard values: the reader can change the first two there.
MAX_MARKED = 6
WEAK_EFFECT = 0.25
STRONG_EFFECT = 0.6
# Only so many sentences of a resume are compared with the job description, and a line in capitals
# of this length is taken for a heading.
MAX_COMPARED = 300
HEADING_LENGTH = range(5, 41)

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
    # How much the passage raises the meaning score, as a share of the strongest effect, or 0.
    effect: float
    # If it raises the score, the position of the passage of the job description closest to it.
    match: int | None = None


@dataclass(frozen=True)
class JobPassage:
    text: str
    # False for a heading, and for all that the model does not read.
    compared: bool = False
    # The position of the passage of the resume closest to it, and how similar the two are. There
    # always is a closest one, also in a resume from another profession.
    nearest: int | None = None
    similarity: float | None = None


@dataclass(frozen=True)
class Standard:
    """From where on the page shows a link or a mark, until the reader changes it."""

    match_limit: float = CLEAR_MATCH_SIMILARITY
    least_effect: float = WEAK_EFFECT
    strong_effect: float = STRONG_EFFECT
    most_marked: int = MAX_MARKED


@dataclass(frozen=True)
class Explanation:
    # The job description. Joined, the texts of its passages are the text that was sent.
    job: list[JobPassage]
    # The resume. The same is true of the texts of its passages.
    passages: list[Passage]
    standard: Standard = Standard()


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


def shares(effects: np.ndarray) -> list[float]:
    """Each effect as a share of the strongest."""
    return (effects / (effects.max(initial=0) or 1.0)).tolist()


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


def can_be_found(pieces: Sequence[str]) -> list[int]:
    """The passages of a resume that a job sentence can lead to: no headings, and not too many."""
    return [
        at
        for at in can_match(pieces, sum(map(len, pieces)))
        if not _in_capitals(pieces[at].strip())
    ][:MAX_COMPARED]


def _in_capitals(line: str) -> bool:
    """Whether it is a heading such as "WORK EXPERIENCE", and not a list such as "AWS, SQL"."""
    only_words = all(letter.isalpha() or letter in " &/" for letter in line)
    return len(line) in HEADING_LENGTH and line.isupper() and only_words


def closest(sentences: np.ndarray, job: np.ndarray) -> list[int]:
    """For each sentence of a resume, the row of the most similar one of the job description.

    The model was trained on whole texts, and is right for about half of such single sentences:
    see ``scripts/check_links.py``.
    """
    return (sentences @ job.T).argmax(axis=1).tolist()


def nearest(job: np.ndarray, sentences: np.ndarray) -> list[tuple[int, float]]:
    """For each sentence of a job description, the row of the most similar one of a resume, and how
    similar the two are."""
    similarities = job @ sentences.T
    return [(int(row.argmax()), float(row.max())) for row in similarities]
