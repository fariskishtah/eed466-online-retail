"""CN2 ordered rule induction using the real CN2 implementation of Orange3 (Orange.classification.rules.CN2Learner).

Settings documented in the report:
  * search: beam search over conjunctions of attribute=value selectors (specialisation), beam_width
  * quality: Laplace accuracy  (k+1)/(n+C)   [Clark & Boswell 1991]  (Orange default would be entropy)
  * stopping: significance (likelihood-ratio statistic, alpha) + minimum covered examples + max rule length
  * selectors: only 'feature == bin' (restrict_equality=True); Orange's optional '!=' selectors are disabled
  * covering: ordered / exclusive — covered training examples (of ALL classes) are removed after each rule
  * prediction: first matching rule wins; explicit default rule (majority of what remains) at the end
Numeric features are discretised into equal-frequency bins whose edges are learned on the ORIGINAL training
set, because CN2 selectors are attribute = value tests. Bins are mapped back to interval conditions.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
import Orange
from Orange.data import Domain, DiscreteVariable, Table
from Orange.classification import rules as R
from .evaluation import Cond, Rule, DecisionList


class CN2Model:
    def __init__(self, preproc, beam_width=5, min_cover=10, max_len=3, evaluator="laplace", alpha=0.05):
        self.pp, self.beam_width, self.min_cover, self.max_len = preproc, beam_width, min_cover, max_len
        self.evaluator, self.alpha = evaluator, alpha
        self.features = list(preproc.features)

    def _domain(self):
        vars_ = []
        for f in self.features:
            e = self.pp.edges_[f]
            vars_.append(DiscreteVariable(f, values=tuple(f"bin{i}" for i in range(len(e) - 1))))
        return Domain(vars_, DiscreteVariable("repeat_60d", values=("0", "1")))

    def _table(self, X: pd.DataFrame, y):
        B = self.pp.bins(X)[self.features].to_numpy(float)
        return Table.from_numpy(self._domain(), B, np.asarray(y, float))

    def fit(self, X_raw: pd.DataFrame, y):
        data = self._table(X_raw, y)
        learner = R.CN2Learner(restrict_equality=True)   # only attribute==bin selectors (no '!=')
        rf = learner.rule_finder
        rf.search_algorithm.beam_width = self.beam_width
        rf.general_validator.max_rule_length = self.max_len
        rf.general_validator.min_covered_examples = self.min_cover
        rf.significance_validator = R.LRSValidator(parent_alpha=self.alpha, default_alpha=self.alpha)
        rf.quality_evaluator = R.LaplaceAccuracyEvaluator() if self.evaluator == "laplace" else R.EntropyEvaluator()
        self.clf_ = learner(data)
        self.learned_ = self.clf_.rule_list
        self._set_decision_list()
        return self

    def _sel_to_cond(self, s) -> Cond:
        f = self.features[s.column]
        e = self.pp.edges_[f]
        i = int(s.value)
        lo = float(e[i]) if i > 0 else None
        hi = float(e[i + 1]) if i < len(e) - 2 else None
        return Cond(f, "in", (lo, hi))

    def _set_decision_list(self):
        rules, default = [], None
        for r in self.learned_:
            if r.length == 0:
                default = int(r.prediction)
                continue
            rules.append(Rule([self._sel_to_cond(s) for s in r.selectors], int(r.prediction),
                              {"orange_curr_class_dist": [float(v) for v in r.curr_class_dist]}))
        if default is None:                      # Orange always appends one; keep a safe fallback
            default = 0
        self.dlist_ = DecisionList(rules, default)

    def decision_list(self) -> DecisionList:
        return self.dlist_

    def predict_orange(self, X_raw: pd.DataFrame) -> np.ndarray:
        """Predictions straight from the Orange classifier (used to cross-check the exported rules)."""
        data = self._table(X_raw, np.zeros(len(X_raw)))
        return np.asarray(self.clf_(data)).astype(int)
