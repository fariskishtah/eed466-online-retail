"""A compact C4.5-STYLE decision tree (not sklearn CART, not a full Quinlan C4.5).

Implemented from Quinlan (1993):
  * entropy, information gain, split information, gain ratio
  * binary numeric threshold search on boundaries between distinct sorted values
  * Quinlan's heuristic: only candidates with information gain >= average gain compete on gain ratio
    (prevents low-information splits winning on a tiny split-info denominator)
  * Release-8 style penalty on numeric thresholds: gain - log2(#thresholds)/N (optional)
  * minimum leaf size, maximum depth, deterministic tie handling
  * reduced-error pruning on a validation set (DIFFERENCE: Quinlan uses pessimistic error pruning)

Differences from original C4.5 (documented in the report):
  * numeric attributes only (all features here are numeric / binary); no multiway nominal splits
  * no missing-value handling by fractional instances (features have no missing values; train medians impute)
  * pruning = validation reduced-error pruning, not pessimistic pruning with confidence factor 25%
  * rule extraction does NOT do C4.5rules' MDL rule-set selection; root-to-leaf rules are exported as-is
  * thresholds are midpoints between adjacent distinct values, rounded to a short decimal when that
    leaves the training partition unchanged (Quinlan uses the largest training value below the midpoint)
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import pandas as pd
from .evaluation import Cond, Rule, DecisionList


# ---------- information-theoretic primitives ----------
def entropy(counts) -> float:
    c = np.asarray(counts, float)
    n = c.sum()
    if n <= 0:
        return 0.0
    p = c[c > 0] / n
    return float(-(p * np.log2(p)).sum())


def _ent_rows(C: np.ndarray) -> np.ndarray:
    """Row-wise entropy of a (m x classes) count matrix."""
    n = C.sum(axis=1, keepdims=True)
    p = np.divide(C, n, out=np.zeros_like(C, dtype=float), where=n > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(p > 0, p * np.log2(p), 0.0)
    return -t.sum(axis=1)


def information_gain(parent_counts, child_counts_list) -> float:
    n = float(np.sum(parent_counts))
    rem = sum(np.sum(c) / n * entropy(c) for c in child_counts_list)
    return entropy(parent_counts) - rem


def split_information(sizes) -> float:
    return entropy(np.asarray(sizes, float))


def gain_ratio(parent_counts, child_counts_list) -> float:
    si = split_information([np.sum(c) for c in child_counts_list])
    return information_gain(parent_counts, child_counts_list) / si if si > 0 else 0.0


# ---------- tree ----------
@dataclass
class Node:
    counts: np.ndarray
    depth: int
    feature: str | None = None
    threshold: float | None = None
    left: "Node | None" = None     # x <= threshold
    right: "Node | None" = None    # x > threshold
    gain: float = 0.0
    gain_ratio: float = 0.0

    @property
    def is_leaf(self):
        return self.feature is None

    @property
    def klass(self) -> int:
        return int(np.argmax(self.counts))   # ties -> smaller class index (deterministic)


class C45Tree:
    def __init__(self, min_leaf=10, max_depth=8, mdl_penalty=True, min_gain=1e-6, n_classes=2):
        self.min_leaf, self.max_depth, self.mdl_penalty, self.min_gain, self.n_classes = min_leaf, max_depth, mdl_penalty, min_gain, n_classes

    # ----- fitting -----
    def fit(self, X: pd.DataFrame, y):
        self.features_ = list(X.columns)
        self._X = X.to_numpy(float)
        self._y = np.asarray(y, int)
        self.root_ = self._grow(np.arange(len(self._y)), 0)
        del self._X, self._y
        return self

    def _counts(self, idx):
        return np.bincount(self._y[idx], minlength=self.n_classes).astype(float)

    def _grow(self, idx, depth) -> Node:
        counts = self._counts(idx)
        node = Node(counts=counts, depth=depth)
        if (counts > 0).sum() <= 1 or len(idx) < 2 * self.min_leaf or depth >= self.max_depth:
            return node
        best = self._best_split(idx, counts)
        if best is None:
            return node
        j, thr, g, gr = best
        m = self._X[idx, j] <= thr
        li, ri = idx[m], idx[~m]
        node.feature, node.threshold, node.gain, node.gain_ratio = self.features_[j], thr, g, gr
        node.left, node.right = self._grow(li, depth + 1), self._grow(ri, depth + 1)
        return node

    def _best_split(self, idx, parent):
        """Best threshold per feature by (adjusted) information gain, then Quinlan's average-gain
        filter, then maximum gain ratio. Ties: lower feature index, then lower threshold."""
        cands = []   # (feature index, threshold, adj_gain, gain_ratio)
        n = len(idx)
        for j in range(self._X.shape[1]):
            x = self._X[idx, j]
            order = np.argsort(x, kind="stable")
            xs, ys = x[order], self._y[idx][order]
            if xs[0] == xs[-1]:
                continue                                   # constant feature: unsplittable
            onehot = np.eye(self.n_classes)[ys]
            cum = np.cumsum(onehot, axis=0)
            bound = np.flatnonzero(xs[:-1] < xs[1:])       # split after position b
            n_left = bound + 1
            ok = (n_left >= self.min_leaf) & ((n - n_left) >= self.min_leaf)
            bound, n_left = bound[ok], n_left[ok]
            if len(bound) == 0:
                continue
            pen = np.log2(max(len(np.unique(xs)) - 1, 1)) / n if self.mdl_penalty else 0.0
            L = cum[bound]
            R = parent - L
            gains = entropy(parent) - (n_left / n) * _ent_rows(L) - ((n - n_left) / n) * _ent_rows(R) - pen
            k = int(np.argmax(gains))                    # first maximum -> lowest threshold on ties
            best = (gains[k], bound[k], L[k], R[k])
            g, b, lc, rc = best
            if g <= self.min_gain:
                continue
            thr = _nice_threshold(xs[b], xs[b + 1])
            gr = gain_ratio(parent, [lc, rc])
            cands.append((j, thr, g, gr))
        if not cands:
            return None
        avg = np.mean([c[2] for c in cands])
        elig = [c for c in cands if c[2] >= avg - 1e-12]
        elig.sort(key=lambda c: (-round(c[3], 12), c[0], c[1]))
        j, thr, g, gr = elig[0]
        return j, thr, g, gr

    # ----- prediction -----
    def _leaf_for(self, row, node=None):
        node = node or self.root_
        while not node.is_leaf:
            node = node.left if row[self.features_.index(node.feature)] <= node.threshold else node.right
        return node

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        A = X[self.features_].to_numpy(float)
        fi = {f: i for i, f in enumerate(self.features_)}
        out = np.empty(len(A), int)
        for r in range(len(A)):
            node = self.root_
            while not node.is_leaf:
                node = node.left if A[r, fi[node.feature]] <= node.threshold else node.right
            out[r] = node.klass
        return out

    # ----- reduced-error pruning (validation) -----
    def prune_rep(self, Xv: pd.DataFrame, yv):
        """Bottom-up: replace a subtree by a leaf (training majority class of that node) when this does not
        increase the validation error (ties prune -> simpler tree)."""
        A = Xv[self.features_].to_numpy(float)
        yv = np.asarray(yv, int)
        fi = {f: i for i, f in enumerate(self.features_)}

        def errs(node, idx):
            if len(idx) == 0:
                return 0
            if node.is_leaf:
                return int((yv[idx] != node.klass).sum())
            m = A[idx, fi[node.feature]] <= node.threshold
            return errs(node.left, idx[m]) + errs(node.right, idx[~m])

        def rec(node, idx):
            if node.is_leaf:
                return
            m = A[idx, fi[node.feature]] <= node.threshold
            rec(node.left, idx[m]); rec(node.right, idx[~m])
            sub = errs(node, idx)
            leaf = int((yv[idx] != node.klass).sum()) if len(idx) else 0
            if leaf <= sub:
                node.feature = node.threshold = node.left = node.right = None

        rec(self.root_, np.arange(len(yv)))
        return self

    # ----- structure -----
    def n_leaves(self, node=None) -> int:
        node = node or self.root_
        return 1 if node.is_leaf else self.n_leaves(node.left) + self.n_leaves(node.right)

    def depth(self, node=None) -> int:
        node = node or self.root_
        return 0 if node.is_leaf else 1 + max(self.depth(node.left), self.depth(node.right))

    def rules(self) -> list[Rule]:
        """Root-to-leaf rules. Repeated tests on one feature along a path are merged (tightest bound),
        which cannot change which rows reach the leaf."""
        out = []

        def walk(node, path):
            if node.is_leaf:
                out.append(Rule(_merge(path), node.klass, {"train_counts": node.counts.tolist()}))
                return
            walk(node.left, path + [(node.feature, "<=", node.threshold)])
            walk(node.right, path + [(node.feature, ">", node.threshold)])

        walk(self.root_, [])
        return out

    def export_text(self, node=None, indent="") -> str:
        node = node or self.root_
        if node.is_leaf:
            return f"{indent}-> class {node.klass}  (train counts {node.counts.astype(int).tolist()})\n"
        s = f"{indent}{node.feature} <= {node.threshold:.6g}  [gain={node.gain:.4f}, gain_ratio={node.gain_ratio:.4f}]\n"
        s += self.export_text(node.left, indent + "    ")
        s += f"{indent}{node.feature} > {node.threshold:.6g}\n"
        s += self.export_text(node.right, indent + "    ")
        return s


def _nice_threshold(lo: float, hi: float) -> float:
    """Threshold between two adjacent distinct values `lo < hi`, preferring a short decimal: the midpoint
    truncated to d decimals (d = 0, 1, ...) is used as soon as lo <= t < hi, so x <= t sends lo left and hi right.
    (Integer-valued data therefore get thresholds such as 'x <= 4' instead of 'x <= 4.5'.)"""
    import math
    mid = (lo + hi) / 2
    for d in range(0, 7):
        t = math.floor(mid * 10 ** d) / 10 ** d
        if lo <= t < hi:
            return float(t)
    return float(mid)


def _merge(path):
    """Merge repeated tests on a feature into a single condition per bound; (<=: min, >: max)."""
    ub, lb, order = {}, {}, []
    for f, op, v in path:
        if f not in order:
            order.append(f)
        if op == "<=":
            ub[f] = min(ub.get(f, np.inf), v)
        else:
            lb[f] = max(lb.get(f, -np.inf), v)
    conds = []
    for f in order:
        if f in lb and f in ub:
            conds.append(Cond(f, "in", (lb[f], ub[f])))
        elif f in ub:
            conds.append(Cond(f, "<=", ub[f]))
        else:
            conds.append(Cond(f, ">", lb[f]))
    return conds


def tree_to_decision_list(tree: C45Tree, X_train: pd.DataFrame, y_train) -> DecisionList:
    """Prediction priority for extracted rules: sort by training Laplace precision (desc), then training
    coverage (desc), then original order. Leaf rules from an unpruned/pruned tree are mutually exclusive and
    exhaustive, so any order reproduces tree predictions; the order matters only after simplification
    (overlap). Fallback (no rule fires) = training majority class."""
    y_train = np.asarray(y_train)
    rules = tree.rules()
    scored = []
    for i, r in enumerate(rules):
        m = r.mask(X_train)
        n, k = int(m.sum()), int((y_train[m] == r.klass).sum())
        lap = (k + 1) / (n + 2)
        r.meta.update({"train_cov": n, "train_laplace": lap})
        scored.append((-lap, -n, i, r))
    scored.sort(key=lambda t: t[:3])
    default = int(np.bincount(y_train, minlength=2).argmax())
    return DecisionList([s[3] for s in scored], default)


def plot_tree(tree: C45Tree, path_rec, name="c45_tree", title="Pruned C4.5-style tree (class 1 = buys within 60 days)"):
    import matplotlib.pyplot as plt
    pos, counter = {}, [0]

    def layout(n, d):
        if n.is_leaf:
            pos[id(n)] = (counter[0], -d); counter[0] += 1
        else:
            layout(n.left, d + 1); layout(n.right, d + 1)
            pos[id(n)] = ((pos[id(n.left)][0] + pos[id(n.right)][0]) / 2, -d)
    layout(tree.root_, 0)
    fig, ax = plt.subplots(figsize=(max(7, counter[0] * 1.25), 1.4 + 1.05 * tree.depth()))

    def draw(n):
        x, y = pos[id(n)]
        if n.is_leaf:
            c = n.counts.astype(int)
            ax.text(x, y, f"class {n.klass}\n[{c[0]}, {c[1]}]", ha="center", va="center", fontsize=9,
                    bbox=dict(boxstyle="round", fc="#cfe8cf" if n.klass == 1 else "#f3cfcf", ec="#444"))
            return
        ax.text(x, y, f"{n.feature}\n<= {n.threshold:.4g}?", ha="center", va="center", fontsize=9,
                bbox=dict(boxstyle="round", fc="#dbe7f5", ec="#444"))
        for ch, lab in ((n.left, "yes"), (n.right, "no")):
            cx, cy = pos[id(ch)]
            ax.annotate("", xy=(cx, cy + 0.22), xytext=(x, y - 0.22), arrowprops=dict(arrowstyle="-", color="#666"))
            ax.text((x + cx) / 2, (y + cy) / 2 + 0.05, lab, fontsize=8, color="#333")
            draw(ch)
    draw(tree.root_)
    ax.set_axis_off(); ax.set_title(title, fontsize=10); ax.set_xlim(-0.6, counter[0] - 0.4); ax.set_ylim(-tree.depth() - 0.5, 0.5)
    return path_rec.figure(fig, name, "Pruned C4.5-style decision tree (leaf boxes show training class counts [class0, class1]).")
