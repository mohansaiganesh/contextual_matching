"""Keyword matching with BM25."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable, Sequence

import numpy as np

# The defaults of rank_bm25, which the published results were obtained with.
K1 = 1.5
B = 0.75
EPSILON = 0.25

Split = Callable[[str], list[str]]


def original_words(text: str) -> list[str]:
    """Splits at single spaces, so it is case- and punctuation-sensitive.

    Kept for the benchmark, because the published results were obtained with it. The app uses
    ``words.plain_words``.
    """
    return text.split(" ")


class KeywordIndex:
    """BM25 over a fixed set of documents: slow to build, fast to query.

    Gives the same scores as ``rank_bm25.BM25Okapi``. ``split`` turns a text into words.
    """

    def __init__(self, documents: Sequence[str], split: Split = original_words) -> None:
        self._split = split
        self._add({}, [], [], documents)

    def extended(self, documents: Sequence[str]) -> KeywordIndex:
        """A new index that also holds ``documents``, without reading the old ones again.

        This index stays usable: the shared vocabulary only gains words that it ignores.
        """
        index = object.__new__(KeywordIndex)
        index._split = self._split
        index._add(self._vocabulary, [self._postings], [self._lengths], documents)
        return index

    def __len__(self) -> int:
        return len(self._lengths)

    def _add(self, vocabulary: dict[str, int], postings, lengths, documents) -> None:
        first = sum(len(part) for part in lengths)
        words, positions, counts, sizes = [], [], [], []
        for position, document in enumerate(documents, start=first):
            tokens = self._split(document)
            sizes.append(len(tokens))
            frequencies = Counter(tokens)
            words += [vocabulary.setdefault(word, len(vocabulary)) for word in frequencies]
            positions += [position] * len(frequencies)
            counts += frequencies.values()
        new = np.array([words, positions, counts], dtype=np.int32).reshape(3, -1).T
        self._vocabulary = vocabulary
        self._size = len(vocabulary)
        self._postings = np.concatenate([*postings, new])
        self._lengths = np.concatenate([*lengths, np.array(sizes, dtype=float)])
        self._weigh()

    def _weigh(self) -> None:
        """Compute what every word adds to the score of every document that holds it."""
        total = len(self._lengths)
        order = np.argsort(self._postings[:, 0], kind="stable")
        words, positions, counts = self._postings[order].T
        document_counts = np.bincount(words, minlength=self._size)
        self._starts = np.concatenate([[0], np.cumsum(document_counts)])
        self._positions = positions.copy()
        if not self._size:
            self._weights = np.zeros(0)
            return
        # Words in more than half of the documents get a small positive weight instead of a
        # negative one.
        by_count = np.array(
            [math.log(total - n + 0.5) - math.log(n + 0.5) for n in range(total + 1)]
        )
        rarity = by_count[document_counts]
        rarity = np.where(rarity < 0, EPSILON * (np.cumsum(rarity)[-1] / self._size), rarity)
        average = self._lengths.sum() / total or 1.0  # 0 when no document has a word
        length_norm = K1 * (1 - B + B * self._lengths / average)
        self._weights = rarity[words] * (counts * (K1 + 1) / (counts + length_norm[positions]))

    def score(self, query: str) -> np.ndarray:
        """One score per document. A word that the query repeats counts every time."""
        scores = np.zeros(len(self._lengths))
        for word in self._split(query):
            number = self._vocabulary.get(word, self._size)
            if number < self._size:
                part = slice(self._starts[number], self._starts[number + 1])
                scores[self._positions[part]] += self._weights[part]
        return scores

    def contributions(self, query: str, positions: Sequence[int]) -> list[dict[str, float]]:
        """For each of these documents, what the words of the query add. They sum to its score."""
        wanted = np.asarray(positions, dtype=np.int32)
        found: list[dict[str, float]] = [{} for _ in positions]
        for word, count in Counter(self._split(query)).items():
            number = self._vocabulary.get(word, self._size)
            if number < self._size:
                start, end = self._starts[number], self._starts[number + 1]
                # The positions of one word are in ascending order.
                at = start + np.searchsorted(self._positions[start:end], wanted)
                at = np.minimum(at, end - 1)
                for row in np.flatnonzero(self._positions[at] == wanted).tolist():
                    found[row][word] = float(count * self._weights[at[row]])
        return found


class BM25Scorer:
    """Word statistics come only from the documents being ranked."""

    def __init__(self, split: Split = original_words) -> None:
        self._split = split

    def score(self, query: str, documents: Sequence[str]) -> np.ndarray:
        return KeywordIndex(documents, self._split).score(query)


class CachedBM25Scorer:
    """Keeps the index of the last documents. For ranking one large pool many times."""

    def __init__(self, split: Split = original_words) -> None:
        self._split = split
        self._documents: Sequence[str] | None = None
        self._index: KeywordIndex | None = None

    def score(self, query: str, documents: Sequence[str]) -> np.ndarray:
        if documents is not self._documents:
            self._documents, self._index = documents, KeywordIndex(documents, self._split)
        return self._index.score(query)
