import numpy as np, pandas as pd, scipy.sparse as sp
from src.association import mine, rule_metrics_from_counts, direct_counts, build_baskets


BASKETS = [["a", "b"], ["a", "b", "c"], ["a", "c"], ["b"], ["a", "b"], ["c"], ["a"], ["a", "b", "c"]]


def _matrix():
    items = sorted({i for b in BASKETS for i in b})
    M = sp.csr_matrix(np.array([[i in b for i in items] for b in BASKETS]))
    return M, items


def test_metrics_formulas_by_hand():
    M, items = _matrix()
    idx = {c: i for i, c in enumerate(items)}
    n, nA, nC, nAC = len(BASKETS), direct_counts(M, idx, ["a"]), direct_counts(M, idx, ["b"]), direct_counts(M, idx, ["a", "b"])
    assert (n, nA, nC, nAC) == (8, 6, 5, 4)
    m = rule_metrics_from_counts(n, nA, nC, nAC)
    assert m["support"] == 4 / 8 and m["confidence"] == 4 / 6 and np.isclose(m["lift"], (4 / 6) / (5 / 8))


def test_fpgrowth_rules_agree_with_direct_counts():
    M, items = _matrix()
    fi, rules = mine(M, items, 0.25, 0.3, 3)
    idx = {c: i for i, c in enumerate(items)}
    assert len(rules) > 0
    for _, r in rules.iterrows():
        A, C = sorted(r.antecedents), sorted(r.consequents)
        m = rule_metrics_from_counts(len(BASKETS), direct_counts(M, idx, A), direct_counts(M, idx, C), direct_counts(M, idx, A + C))
        assert np.allclose([m["support"], m["confidence"], m["lift"]], [r.support, r.confidence, r.lift])


def test_basket_construction_collapses_repeats_keeps_singletons_drops_nonmerch():
    df = pd.DataFrame({"InvoiceNo": ["1", "1", "1", "2", "3"], "StockCode": ["A", "A", "B", "A", "POST"],
                       "IsNonMerch": [False, False, False, False, True]})
    M, inv, items, st = build_baskets(df)
    assert M.shape == (2, 2) and M.sum() == 3           # invoice 3 has only postage -> dropped; A repeated once
    assert st["single_item_baskets"] == 1 and st["invoices_dropped_no_merchandise"] == 1
