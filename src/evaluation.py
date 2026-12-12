"""Shared rule data structures (used by C4.5 and CN2) and classification metrics."""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
import pandas as pd

CLASSES = (0, 1)   # explicit class order: 0 = no purchase in next 60 days, 1 = purchase


@dataclass(frozen=True)
class Cond:
    """One condition. op '<=' / '>' compare to a threshold; op 'in' means lo < x <= hi (None = unbounded)."""
    feature: str
    op: str
    value: object

    def mask(self, X: pd.DataFrame) -> np.ndarray:
        x = X[self.feature].to_numpy(float)
        if self.op == "<=":
            return x <= self.value
        if self.op == ">":
            return x > self.value
        if self.op == "in":
            lo, hi = self.value
            m = np.ones(len(x), bool)
            if lo is not None:
                m &= x > lo
            if hi is not None:
                m &= x <= hi
            return m
        raise ValueError(self.op)

    def text(self) -> str:
        if self.op in ("<=", ">"):
            return f"{self.feature} {self.op} {_fmt(self.value)}"
        lo, hi = self.value
        if lo is None:
            return f"{self.feature} <= {_fmt(hi)}"
        if hi is None:
            return f"{self.feature} > {_fmt(lo)}"
        return f"{self.feature} in ({_fmt(lo)}, {_fmt(hi)}]"


def _fmt(v):
    return f"{v:.6g}" if isinstance(v, (float, np.floating)) else str(v)


@dataclass
class Rule:
    conds: list
    klass: int
    meta: dict = field(default_factory=dict)

    def mask(self, X: pd.DataFrame) -> np.ndarray:
        m = np.ones(len(X), bool)
        for c in self.conds:
            m &= c.mask(X)
        return m

    @property
    def length(self) -> int:
        return len(self.conds)

    def text(self) -> str:
        body = " AND ".join(c.text() for c in self.conds) if self.conds else "TRUE (default)"
        return f"IF {body} THEN class={self.klass}"


class DecisionList:
    """Ordered rules, first match wins; explicit default class when nothing fires."""

    def __init__(self, rules: list[Rule], default_class: int):
        self.rules = list(rules)
        self.default_class = int(default_class)

    def first_match(self, X: pd.DataFrame) -> np.ndarray:
        idx = np.full(len(X), -1, int)
        for i, r in enumerate(self.rules):
            m = r.mask(X) & (idx == -1)
            idx[m] = i
        return idx

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        idx = self.first_match(X)
        out = np.full(len(X), self.default_class, int)
        for i, r in enumerate(self.rules):
            out[idx == i] = r.klass
        return out

    def table(self, X: pd.DataFrame, y: np.ndarray, label="") -> pd.DataFrame:
        """Raw coverage (rule alone), effective coverage (rows for which the rule is the FIRST match)
        and precision of both. Last row is the default rule (rows no rule fires on)."""
        y = np.asarray(y)
        idx = self.first_match(X)
        rows = []
        for i, r in enumerate(self.rules):
            raw_m = r.mask(X)
            eff_m = idx == i
            rows.append({"order": i + 1, "rule": r.text(), "n_conditions": r.length, "predicted_class": r.klass,
                         "raw_coverage": int(raw_m.sum()), "effective_coverage": int(eff_m.sum()),
                         "raw_precision": _prec(y[raw_m], r.klass), "effective_precision": _prec(y[eff_m], r.klass)})
        d = idx == -1
        rows.append({"order": len(self.rules) + 1, "rule": f"DEFAULT -> class={self.default_class}", "n_conditions": 0,
                     "predicted_class": self.default_class, "raw_coverage": int(d.sum()), "effective_coverage": int(d.sum()),
                     "raw_precision": _prec(y[d], self.default_class), "effective_precision": _prec(y[d], self.default_class)})
        t = pd.DataFrame(rows)
        if label:
            t.insert(0, "dataset", label)
        return t

    @property
    def n_rules(self):
        return len(self.rules)

    @property
    def total_conditions(self):
        return sum(r.length for r in self.rules)


def _prec(y_sub, klass):
    return float((y_sub == klass).mean()) if len(y_sub) else float("nan")


def confusion(y_true, y_pred) -> np.ndarray:
    """Rows = true class (0,1), columns = predicted class (0,1)."""
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    return np.array([[int(((y_true == a) & (y_pred == b)).sum()) for b in CLASSES] for a in CLASSES])


def metrics(y_true, y_pred) -> dict:
    cm = confusion(y_true, y_pred)
    tn, fp, fn, tp = cm[0, 0], cm[0, 1], cm[1, 0], cm[1, 1]
    n = cm.sum()
    def sdiv(a, b):
        return float(a / b) if b else 0.0
    p1, r1 = sdiv(tp, tp + fp), sdiv(tp, tp + fn)
    p0, r0 = sdiv(tn, tn + fn), sdiv(tn, tn + fp)
    f1 = sdiv(2 * p1 * r1, p1 + r1)
    f0 = sdiv(2 * p0 * r0, p0 + r0)
    return {"n": int(n), "accuracy": sdiv(tp + tn, n), "precision_pos": p1, "recall_pos": r1, "f1_pos": f1,
            "precision_neg": p0, "recall_neg": r0, "f1_neg": f0, "macro_f1": (f1 + f0) / 2,
            "balanced_accuracy": (r1 + r0) / 2, "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}


def majority_baseline(y_train, y_eval) -> dict:
    maj = int(np.bincount(y_train, minlength=2).argmax())
    m = metrics(y_eval, np.full(len(y_eval), maj))
    m["majority_class"] = maj
    return m
