import math

import pytest

from contextual_matching.evaluation.benchmark import evaluate, format_table
from contextual_matching.evaluation.metrics import (
    average_precision,
    ndcg,
    precision,
    reciprocal_rank,
)


def test_metrics_on_a_worked_example():
    relevance = [0, 1, 1, 0, 1]
    assert precision(relevance) == 3 / 5
    assert reciprocal_rank(relevance) == 1 / 2
    assert average_precision(relevance) == pytest.approx((1 / 2 + 2 / 3 + 3 / 5) / 3)
    assert average_precision(relevance, 5) == pytest.approx((1 / 2 + 2 / 3 + 3 / 5) / 5)
    gain = 1 / math.log2(3) + 1 / math.log2(4) + 1 / math.log2(6)
    ideal = sum(1 / math.log2(rank + 1) for rank in range(1, 6))
    assert ndcg(relevance, 5) == pytest.approx(gain / ideal)


def test_nothing_relevant_scores_zero():
    relevance = [0, 0, 0]
    assert average_precision(relevance) == 0
    assert average_precision(relevance, 5) == 0
    assert reciprocal_rank(relevance) == 0
    assert ndcg(relevance, 5) == 0


def test_default_average_precision_ignores_missed_results():
    assert average_precision([1, 0, 0, 0, 0]) == 1.0
    assert average_precision([1, 0, 0, 0, 0], total_relevant=5) == pytest.approx(0.2)


def test_ndcg_is_perfect_when_every_relevant_result_comes_first():
    assert ndcg([1, 1, 0, 0, 0], total_relevant=2) == pytest.approx(1.0)


class MarkerScorer:
    def score(self, query, documents):
        return [float("good" in document) for document in documents]


class ConstantScorer:
    def score(self, query, documents):
        return [1.0] * len(documents)


def make_queries(count):
    pos = [f"good {i}" for i in range(5)]
    neg = [f"other {i}" for i in range(15)]
    return [{"label": "x", "description": "q", "pos": pos, "neg": neg}] * count


def test_evaluate_perfect_ranking():
    result = evaluate(MarkerScorer(), make_queries(3))
    assert (result.correct, result.retrieved) == (15, 15)
    assert result.accuracy == result.mrr == result.map == result.map_all_relevant == 1
    assert "100.0% (15/15)" in format_table({"marker": result})


def test_tied_scores_do_not_favour_matching_resumes():
    result = evaluate(ConstantScorer(), make_queries(200))
    assert 0.15 < result.accuracy < 0.35  # chance level is 5 in 20


def test_evaluate_rejects_empty_set():
    with pytest.raises(ValueError, match="empty"):
        evaluate(MarkerScorer(), [])
