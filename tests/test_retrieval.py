import numpy as np

from contextual_matching.retrieval.base import rank_indices
from contextual_matching.retrieval.bm25 import BM25Scorer
from contextual_matching.retrieval.hybrid import HybridScorer, scale_by_max


class Fixed:
    def __init__(self, *scores):
        self.scores = np.array(scores, dtype=float)

    def score(self, query, documents):
        return self.scores


def test_bm25_prefers_the_document_with_the_query_words():
    documents = ["python django sql", "network cisco router", "project budget planning"]
    assert rank_indices(BM25Scorer().score("cisco router", documents))[0] == 1


def test_hybrid_matches_the_published_formula():
    hybrid = HybridScorer(Fixed(0.8, 0.4), Fixed(5, 10), dense_weight=1.1)
    np.testing.assert_allclose(hybrid.score("q", ["a", "b"]), [1.1 + 0.5, 0.55 + 1.0])


def test_scaling_handles_non_positive_maximum():
    np.testing.assert_array_equal(scale_by_max(np.zeros(3)), np.zeros(3))
    scaled = scale_by_max(np.array([-4.0, -1.0, -2.0]))
    assert np.isfinite(scaled).all()
    assert list(rank_indices(scaled)) == [1, 2, 0]


def test_ties_keep_their_order():
    assert list(rank_indices(np.array([1.0, 2.0, 1.0]))) == [1, 0, 2]
