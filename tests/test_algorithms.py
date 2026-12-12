import numpy as np, pandas as pd, pytest
from src.c45 import entropy, information_gain, split_information, gain_ratio, C45Tree, tree_to_decision_list
from src.evaluation import Cond, Rule, DecisionList, metrics, confusion
from src.classification_dataset import TrainPreprocessor, random_oversample
from src.cn2_model import CN2Model


def test_entropy_and_gain_quinlan_weather_example():
    # Quinlan's play-tennis data: 9 yes / 5 no; Outlook = sunny(2,3) overcast(4,0) rain(3,2)
    assert entropy([9, 5]) == pytest.approx(0.940286, abs=1e-5)
    kids = [[2, 3], [4, 0], [3, 2]]
    assert information_gain([9, 5], kids) == pytest.approx(0.247, abs=1e-3)
    assert split_information([5, 4, 5]) == pytest.approx(1.577, abs=1e-3)
    assert gain_ratio([9, 5], kids) == pytest.approx(0.156, abs=1e-3)


def test_numeric_threshold_is_between_class_boundary():
    X = pd.DataFrame({"x": [1, 2, 3, 10, 11, 12]})
    t = C45Tree(min_leaf=1, mdl_penalty=False).fit(X, [0, 0, 0, 1, 1, 1])
    assert t.root_.feature == "x" and 3 <= t.root_.threshold < 10
    assert (t.predict(X) == [0, 0, 0, 1, 1, 1]).all()


def test_constant_feature_never_split_and_single_class_is_leaf():
    X = pd.DataFrame({"c": [5.0] * 8})
    t = C45Tree(min_leaf=1).fit(X, [0, 1] * 4)
    assert t.root_.is_leaf
    t2 = C45Tree(min_leaf=1).fit(pd.DataFrame({"x": range(8)}), [1] * 8)
    assert t2.root_.is_leaf and t2.root_.klass == 1


def test_min_leaf_respected():
    rng = np.random.default_rng(0)
    X = pd.DataFrame({"x": rng.normal(size=200), "z": rng.normal(size=200)})
    y = (X.x + 0.5 * rng.normal(size=200) > 0).astype(int)
    t = C45Tree(min_leaf=25, mdl_penalty=False).fit(X, y)
    def leaves(n):
        return [n] if n.is_leaf else leaves(n.left) + leaves(n.right)
    assert all(l.counts.sum() >= 25 for l in leaves(t.root_))


def test_gain_ratio_heuristic_avoids_id_like_feature():
    # a unique-id column has the max raw gain; with average-gain filter + gain ratio the informative binary feature wins
    n = 40
    y = np.array([0, 1] * (n // 2))
    X = pd.DataFrame({"id": np.arange(n, dtype=float), "signal": (y + (np.arange(n) % 10 == 0)) % 2})
    t = C45Tree(min_leaf=2, mdl_penalty=False, max_depth=1).fit(X, y)
    assert t.root_.feature == "signal"


def test_tree_traversal_equals_extracted_rules():
    rng = np.random.default_rng(1)
    X = pd.DataFrame(rng.integers(0, 20, size=(300, 3)).astype(float), columns=list("abc"))
    y = ((X.a > 8) ^ (X.b > 12)).astype(int).to_numpy()
    t = C45Tree(min_leaf=3).fit(X, y)
    dl = tree_to_decision_list(t, X, y)
    assert (dl.predict(X) == t.predict(X)).all()
    # mutually exclusive and exhaustive
    assert (np.sum([r.mask(X) for r in dl.rules], axis=0) == 1).all()


def test_decision_list_first_match_default_and_effective_coverage():
    X = pd.DataFrame({"a": [1, 2, 3, 4, 5, 6.0]})
    r1 = Rule([Cond("a", "<=", 3)], 1)
    r2 = Rule([Cond("a", "<=", 5)], 0)       # overlaps r1; only a in {4,5} is effective
    dl = DecisionList([r1, r2], default_class=1)
    assert dl.predict(X).tolist() == [1, 1, 1, 0, 0, 1]
    t = dl.table(X, np.array([1, 1, 0, 0, 0, 1]))
    assert t.raw_coverage.tolist() == [3, 5, 1] and t.effective_coverage.tolist() == [3, 2, 1]
    # reversing the order changes the prediction: order is preserved/meaningful
    assert DecisionList([r2, r1], 1).predict(X).tolist() == [0, 0, 0, 0, 0, 1]


def _toy():
    rng = np.random.default_rng(3)
    n = 600
    X = pd.DataFrame({"a": rng.integers(0, 10, n).astype(float), "b": rng.integers(0, 10, n).astype(float)})
    y = ((X.a >= 7) | (X.b <= 1)).astype(int).to_numpy()
    return X, y


def test_cn2_sequential_covering_matches_orange_and_removes_covered_rows():
    X, y = _toy()
    pp = TrainPreprocessor(["a", "b"], 5).fit(X.assign(y=y))
    m = CN2Model(pp, beam_width=5, min_cover=5, max_len=2).fit(X, y)
    dl = m.decision_list()
    assert dl.n_rules >= 1
    assert (dl.predict(X) == m.predict_orange(X)).all()               # same first-match semantics as Orange
    first = dl.first_match(X)
    for k, r in enumerate(dl.rules):                                   # class distribution seen by rule k when it was learned
        remaining = np.bincount(y[first == k], minlength=2)            # = rows not covered by earlier rules, covered by rule k
        assert np.allclose(r.meta["orange_curr_class_dist"], remaining)
    assert metrics(y, dl.predict(X))["accuracy"] > 0.9


def test_oversampling_duplicates_only_minority_and_is_reproducible():
    X = pd.DataFrame({"x": range(10)}); y = np.array([0] * 8 + [1] * 2)
    X2, y2, idx = random_oversample(X, y, 42)
    assert np.bincount(y2).tolist() == [8, 8] and (idx[:10] == np.arange(10)).all()
    assert set(idx[10:]) <= {8, 9}
    assert (random_oversample(X, y, 42)[2] == idx).all()


def test_metrics_confusion_order():
    cm = confusion([0, 0, 1, 1, 1], [0, 1, 1, 1, 0])
    assert cm.tolist() == [[1, 1], [1, 2]]
    m = metrics([0, 0, 1, 1, 1], [0, 1, 1, 1, 0])
    assert m["accuracy"] == pytest.approx(0.6) and m["recall_pos"] == pytest.approx(2 / 3)
