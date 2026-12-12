"""Validation-driven simplification of rules inside a whole ordered decision list.

Acceptance criterion (fixed in config.yaml BEFORE any test evaluation):
  an edit (removing ONE condition from ONE rule) is accepted iff, for the WHOLE edited decision list,
    (a) validation macro-F1 does not drop by more than `max_val_macro_f1_drop` w.r.t. the current list, and
    (b) the edited rule's training Laplace precision (on its raw coverage) is not lower than the
        original rule's by more than 0.03.
  Among acceptable single-condition removals the one with the highest validation macro-F1 is applied; the
  process repeats for the same rule until no acceptable edit remains or one condition is left.
Rule ORDER is never changed, so decision-list (first-match) semantics are preserved; every accepted edit
is tested as part of the complete list, never in isolation. Test data are not used here.
"""
from __future__ import annotations
import copy
import numpy as np
import pandas as pd
from .evaluation import Rule, DecisionList, metrics

LAPLACE_TOL = 0.03


def _laplace(rule: Rule, X, y):
    m = rule.mask(X)
    n = int(m.sum())
    k = int((np.asarray(y)[m] == rule.klass).sum())
    return (k + 1) / (n + 2)


def _val_f1(dl: DecisionList, Xv, yv) -> float:
    return metrics(yv, dl.predict(Xv))["macro_f1"]


def simplify(dl: DecisionList, Xtr, ytr, Xv, yv, max_rules: int, max_drop: float):
    """Return (simplified DecisionList, log DataFrame of every accepted edit)."""
    cur = DecisionList([copy.deepcopy(r) for r in dl.rules], dl.default_class)
    eff = cur.first_match(Xtr)
    cover = [(int((eff == i).sum()), i) for i in range(len(cur.rules)) if cur.rules[i].length >= 2]
    chosen = [i for _, i in sorted(cover, key=lambda t: (-t[0], t[1]))[:max_rules]]
    log = []
    for i in sorted(chosen):
        while cur.rules[i].length >= 2:
            base_f1 = _val_f1(cur, Xv, yv)
            before = cur.rules[i]
            best = None
            for j in range(before.length):
                cand_rule = Rule([c for k, c in enumerate(before.conds) if k != j], before.klass, dict(before.meta))
                trial = DecisionList(cur.rules[:i] + [cand_rule] + cur.rules[i + 1:], cur.default_class)
                f1 = _val_f1(trial, Xv, yv)
                ok_f1 = f1 >= base_f1 - max_drop - 1e-12
                ok_prec = _laplace(cand_rule, Xtr, ytr) >= _laplace(before, Xtr, ytr) - LAPLACE_TOL
                if ok_f1 and ok_prec and (best is None or f1 > best[0] + 1e-12):
                    best = (f1, j, cand_rule, trial)
            if best is None:
                break
            f1, j, cand_rule, trial = best
            log.append({
                "rule_position": i + 1,
                "removed_condition": before.conds[j].text(),
                "rule_before": before.text(), "rule_after": cand_rule.text(),
                "conditions_before": before.length, "conditions_after": cand_rule.length,
                "train_raw_coverage_before": int(before.mask(Xtr).sum()), "train_raw_coverage_after": int(cand_rule.mask(Xtr).sum()),
                "train_raw_precision_before": _prec(before, Xtr, ytr), "train_raw_precision_after": _prec(cand_rule, Xtr, ytr),
                "val_macro_f1_list_before": base_f1, "val_macro_f1_list_after": f1,
            })
            cur = trial
    return cur, pd.DataFrame(log)


def _prec(rule, X, y):
    m = rule.mask(X)
    return float((np.asarray(y)[m] == rule.klass).mean()) if m.any() else float("nan")
