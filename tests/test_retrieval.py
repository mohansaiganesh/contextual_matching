import numpy as np
from rank_bm25 import BM25Okapi

from contextual_matching.retrieval.base import rank_indices
from contextual_matching.retrieval.bm25 import BM25Scorer, KeywordIndex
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


def make_documents(count, seed=0):
    """Common and rare words, so that some appear in most documents and some in only one."""
    rng = np.random.default_rng(seed)
    words = [f"w{number}" for number in range(300)]
    return [
        " ".join(words[min(299, int(n))] for n in rng.exponential(40, size=rng.integers(5, 80)))
        for _ in range(count)
    ]


def test_keyword_index_gives_the_scores_of_rank_bm25():
    query = "w0 w1 w1 w40 w250 unknown"
    for count in (1, 2, 5, 60):
        documents = make_documents(count)
        expected = BM25Okapi([d.split(" ") for d in documents]).get_scores(query.split(" "))
        np.testing.assert_allclose(KeywordIndex(documents).score(query), expected, rtol=1e-12)


def test_extending_an_index_equals_building_it_at_once():
    documents = make_documents(40)
    first = KeywordIndex(documents[:25])
    before = first.score("w3 w200")
    both = first.extended(documents[25:])
    np.testing.assert_array_equal(both.score("w3 w200"), KeywordIndex(documents).score("w3 w200"))
    # The old index can still be answering another request.
    np.testing.assert_array_equal(first.score("w3 w200"), before)
    assert (len(first), len(both)) == (25, 40)
