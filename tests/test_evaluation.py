from __future__ import annotations

import pytest

from app.services.evaluation import ndcg_at_k, recall_at_k, reciprocal_rank


def test_recall_at_k():
    assert recall_at_k(["a", "b", "c"], {"a", "c"}, 2) == 0.5


def test_reciprocal_rank():
    assert reciprocal_rank(["wrong", "right", "later"], {"right"}) == 0.5
    assert reciprocal_rank(["wrong"], {"right"}) == 0.0


def test_ndcg_at_k_rewards_relevant_items_early():
    assert ndcg_at_k(["right", "wrong"], {"right"}, 2) == 1.0
    assert ndcg_at_k(["wrong", "right"], {"right"}, 2) < 1.0


@pytest.mark.parametrize("metric", [recall_at_k, ndcg_at_k])
def test_k_must_be_positive(metric):
    with pytest.raises(ValueError, match="k must be"):
        metric(["a"], {"a"}, 0)
