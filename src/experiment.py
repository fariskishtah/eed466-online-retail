"""Classification experiment: split, tune on validation, optional oversampling, simplify, evaluate once on test."""
from __future__ import annotations
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from .classification_dataset import (FEATURES, TARGET, TrainPreprocessor, build_dataset, random_oversample, stratified_split)
from .c45 import C45Tree, tree_to_decision_list, plot_tree
from .cn2_model import CN2Model
from .evaluation import DecisionList, metrics, majority_baseline, confusion
from .rule_simplification import simplify


def _row(model, variant, split, m, dl=None, leaves=None):
    r = {"model": model, "variant": variant, "split": split, **{k: m[k] for k in
         ["n", "accuracy", "macro_f1", "balanced_accuracy", "precision_pos", "recall_pos", "f1_pos", "tn", "fp", "fn", "tp"]}}
    if dl is not None:
        r["n_rules"] = leaves if leaves is not None else dl.n_rules
        r["total_conditions"] = dl.total_conditions
        r["mean_rule_length"] = dl.total_conditions / max(dl.n_rules, 1)
    return r


def run_classification(cfg: dict, identified: pd.DataFrame, rec) -> dict:
    c = cfg["classification"]
    seed = cfg["seed"]
    out: dict = {}
    # ---------- dataset, split ----------
    ds, info = build_dataset(identified, c["cutoff_date"], c["outcome_start"], c["outcome_end_exclusive"], c["recent_window_days"])
    out["dataset_info"] = info
    tr, va, te = stratified_split(ds, c["split"], seed)
    split_tab = []
    for nm, d in (("train", tr), ("validation", va), ("test", te)):
        n1 = int(d[TARGET].sum())
        split_tab.append({"split": nm, "customers": len(d), "class0_no_purchase": len(d) - n1, "class1_purchase": n1,
                          "class0_pct": 100 * (len(d) - n1) / len(d), "class1_pct": 100 * n1 / len(d)})
    split_tab = pd.DataFrame(split_tab)
    rec.table(split_tab, "class_distribution_by_split", "Target class distribution per split.")
    ds_out = pd.concat([tr.assign(split="train"), va.assign(split="validation"), te.assign(split="test")])
    rec.processed(ds_out.sort_values("CustomerID"), "classification_dataset")
    minority_share = float(min(ds[TARGET].mean(), 1 - ds[TARGET].mean()))
    thr = c["imbalance_minority_share_threshold"]
    imb = {"minority_share": minority_share, "criterion": f"minority-class share < {thr:.0%}", "meaningful_imbalance": bool(minority_share < thr),
           "majority_to_minority_ratio": float((1 - minority_share) / minority_share)}
    out["imbalance"] = imb

    pp = TrainPreprocessor(FEATURES, c["cn2"]["bins"]).fit(tr)
    Xtr, Xva, Xte, Xall = pp.transform(tr), pp.transform(va), pp.transform(te), pp.transform(ds)
    ytr, yva, yte, yall = (d[TARGET].to_numpy(int) for d in (tr, va, te, ds))
    out["train_medians"] = pp.medians_.to_dict()
    out["bin_edges"] = {f: [float(v) for v in e] for f, e in pp.edges_.items()}
    rec.table(pd.DataFrame([{"feature": f, "bin_edges_train_equal_frequency": ", ".join(f"{v:.6g}" for v in e)} for f, e in pp.edges_.items()]),
              "cn2_bin_edges", "Equal-frequency bin edges learned on the training split (used by CN2).")
    maj_val, maj_test = majority_baseline(ytr, yva), majority_baseline(ytr, yte)
    out["majority_baseline"] = {"validation": maj_val, "test": maj_test}

    # ---------- training variants ----------
    Xos, yos, _ = random_oversample(Xtr, ytr, seed)
    variants = {"original": (Xtr, ytr), "oversampled": (Xos, yos)}
    out["oversampling"] = {"train_original_counts": np.bincount(ytr).tolist(), "train_oversampled_counts": np.bincount(yos).tolist(),
                           "validation_counts_unchanged": np.bincount(yva).tolist(), "test_counts_unchanged": np.bincount(yte).tolist()}

    models, grids = {}, []
    for vname, (Xv_, yv_) in variants.items():
        # ----- C4.5-style: tune min_leaf on validation, prune on validation -----
        best = None
        for ml in c["c45"]["min_leaf_grid"]:
            t = C45Tree(min_leaf=ml, max_depth=c["c45"]["max_depth"], mdl_penalty=c["c45"]["mdl_numeric_penalty"]).fit(Xv_, yv_)
            leaves_unpruned = t.n_leaves()
            f1_unpruned = metrics(yva, t.predict(Xva))["macro_f1"]
            t.prune_rep(Xva, yva)
            m = metrics(yva, t.predict(Xva))
            grids.append({"algorithm": "C4.5-style", "variant": vname, "min_leaf": ml, "max_len": "", "min_cover": "",
                          "leaves_unpruned": leaves_unpruned, "val_macro_f1_unpruned": f1_unpruned,
                          "leaves_pruned": t.n_leaves(), "val_macro_f1": m["macro_f1"], "val_accuracy": m["accuracy"]})
            key = (-round(m["macro_f1"], 4), t.n_leaves(), ml)
            if best is None or key < best[0]:
                best = (key, ml, t)
        _, ml, t = best
        dl = tree_to_decision_list(t, Xtr, ytr)
        assert (dl.predict(Xte) == t.predict(Xte)).all() and (dl.predict(Xva) == t.predict(Xva)).all()
        models[("c45", vname)] = {"obj": t, "dl": dl, "params": {"min_leaf": ml, "max_depth": c["c45"]["max_depth"]}, "leaves": t.n_leaves()}
        # ----- CN2 (Orange): tune min_cover x max_len on validation -----
        best = None
        for mc in c["cn2"]["min_cover_grid"]:
            for L in c["cn2"]["max_len_grid"]:
                cm = CN2Model(pp, c["cn2"]["beam_width"], mc, L, c["cn2"]["evaluator"], c["cn2"]["significance_alpha"]).fit(Xv_, yv_)
                d_ = cm.decision_list()
                m = metrics(yva, d_.predict(Xva))
                grids.append({"algorithm": "CN2 (Orange)", "variant": vname, "min_leaf": "", "max_len": L, "min_cover": mc,
                              "leaves_unpruned": "", "val_macro_f1_unpruned": "", "leaves_pruned": d_.n_rules,
                              "val_macro_f1": m["macro_f1"], "val_accuracy": m["accuracy"]})
                key = (-round(m["macro_f1"], 4), d_.total_conditions, mc, L)
                if best is None or key < best[0]:
                    best = (key, mc, L, cm)
        _, mc, L, cm = best
        d_ = cm.decision_list()
        assert (d_.predict(Xte) == cm.predict_orange(Xte)).all() and (d_.predict(Xva) == cm.predict_orange(Xva)).all()
        models[("cn2", vname)] = {"obj": cm, "dl": d_, "params": {"min_cover": mc, "max_rule_length": L, "beam_width": c["cn2"]["beam_width"],
                                                                 "quality": c["cn2"]["evaluator"], "alpha": c["cn2"]["significance_alpha"]}, "leaves": d_.n_rules}
    grid_df = pd.DataFrame(grids)
    rec.table(grid_df, "tuning_grid_validation", "Validation macro-F1 for every hyper-parameter setting.")

    # ---------- variant selection (validation only, locked before test) ----------
    sel = {}
    for algo in ("c45", "cn2"):
        f_o = metrics(yva, models[(algo, "original")]["dl"].predict(Xva))["macro_f1"]
        f_s = metrics(yva, models[(algo, "oversampled")]["dl"].predict(Xva))["macro_f1"]
        use_os = bool(imb["meaningful_imbalance"] and f_s > f_o + 0.01)
        sel[algo] = {"val_macro_f1_original": f_o, "val_macro_f1_oversampled": f_s,
                     "rule": "oversampled iff imbalance is meaningful AND validation macro-F1 gain > 0.01",
                     "selected_variant": "oversampled" if use_os else "original"}
    out["variant_selection"] = sel
    out["selected_params"] = {f"{a}_{v}": models[(a, v)]["params"] for (a, v) in models}

    # ---------- simplification on the SELECTED variant (train+validation only) ----------
    sc = c["simplification"]
    simp, simp_logs = {}, []
    for algo in ("c45", "cn2"):
        v = sel[algo]["selected_variant"]
        dl = models[(algo, v)]["dl"]
        sdl, log = simplify(dl, Xtr, ytr, Xva, yva, sc["max_rules_per_model"], sc["max_val_macro_f1_drop"])
        simp[algo] = sdl
        if len(log):
            log.insert(0, "algorithm", "C4.5-style" if algo == "c45" else "CN2")
            simp_logs.append(log)
    simp_log = pd.concat(simp_logs, ignore_index=True) if simp_logs else pd.DataFrame()
    rec.table(simp_log, "rule_simplification_log", "Accepted rule simplifications (whole-list validation check).")

    # ---------- evaluation (test labels first touched here) ----------
    rows, cms = [], {}
    for split, X_, y_, base in (("validation", Xva, yva, maj_val), ("test", Xte, yte, maj_test)):
        mb = {k: base[k] for k in base}
        rows.append({"model": "Majority baseline", "variant": "train majority class", "split": split, **{k: mb[k] for k in
                     ["n", "accuracy", "macro_f1", "balanced_accuracy", "precision_pos", "recall_pos", "f1_pos", "tn", "fp", "fn", "tp"]}})
    for (algo, v), mdl in models.items():
        name = "C4.5-style" if algo == "c45" else "CN2 (Orange)"
        for split, X_, y_ in (("validation", Xva, yva), ("test", Xte, yte)):
            m = metrics(y_, mdl["dl"].predict(X_))
            rows.append(_row(name, v + ("  [selected]" if sel[algo]["selected_variant"] == v else "  [sensitivity]"), split, m, mdl["dl"], mdl["leaves"]))
    for algo, sdl in simp.items():
        name = "C4.5-style" if algo == "c45" else "CN2 (Orange)"
        for split, X_, y_ in (("validation", Xva, yva), ("test", Xte, yte)):
            m = metrics(y_, sdl.predict(X_))
            rows.append(_row(name, "selected + simplified rules", split, m, sdl))
    comp = pd.DataFrame(rows)
    rec.table(comp, "model_comparison", "Validation and test performance of all locked variants.")
    out["comparison"] = comp.to_dict("records")

    # ---------- rule exports ----------
    for algo in ("c45", "cn2"):
        v = sel[algo]["selected_variant"]
        dl = models[(algo, v)]["dl"]
        parts = [dl.table(Xtr, ytr, "train_original"), dl.table(Xva, yva, "validation"), dl.table(Xte, yte, "test"), dl.table(Xall, yall, "all_eligible_customers")]
        rec.table(pd.concat(parts, ignore_index=True), f"{algo}_rules_{v}", f"{algo} selected rules with coverage/precision.")
        sdl = simp[algo]
        parts = [sdl.table(Xtr, ytr, "train_original"), sdl.table(Xva, yva, "validation"), sdl.table(Xte, yte, "test")]
        rec.table(pd.concat(parts, ignore_index=True), f"{algo}_rules_simplified", f"{algo} simplified rules.")
        txt = f"# {algo.upper()} selected rules (variant: {v}); class 1 = purchase in next 60 days\n"
        txt += "# coverage/precision are on the ORIGINAL (not resampled) training customers\n\n"
        t_ = dl.table(Xtr, ytr, "train")
        for _, r in t_.iterrows():
            txt += f"{r['order']:>2}. {r['rule']}\n    raw_cov={r['raw_coverage']} eff_cov={r['effective_coverage']} raw_prec={r['raw_precision']:.3f} eff_prec={r['effective_precision']:.3f}\n"
        rec.text(txt, f"{algo}_rules.txt", "rules")
        txt = f"# {algo.upper()} simplified rules\n"
        for _, r in sdl.table(Xtr, ytr, "train").iterrows():
            txt += f"{r['order']:>2}. {r['rule']}\n    raw_cov={r['raw_coverage']} eff_cov={r['effective_coverage']} raw_prec={r['raw_precision']:.3f}\n"
        rec.text(txt, f"{algo}_rules_simplified.txt", "rules")
    tsel = models[("c45", sel["c45"]["selected_variant"])]["obj"]
    rec.text(tsel.export_text(), "c45_tree.txt", "rules")
    plot_tree(tsel, rec)
    out["c45_tree"] = {"leaves": tsel.n_leaves(), "depth": tsel.depth(), "root_feature": tsel.root_.feature}

    # entropy walk-through of the root split (for the report/viva)
    root = tsel.root_
    pc = root.counts
    out["root_split_example"] = {"feature": root.feature, "threshold": root.threshold, "parent_counts": pc.tolist(),
                                 "gain": root.gain, "gain_ratio": root.gain_ratio}

    # ---------- figures ----------
    fig, ax = plt.subplots(1, 3, figsize=(10, 3.2))
    fig.suptitle("Class distribution (1 = purchase in next 60 days)", fontsize=10)
    for a, (_, r) in zip(ax, split_tab.iterrows()):
        a.bar(["0", "1"], [r.class0_no_purchase, r.class1_purchase], color=["#c27a7a", "#7aa6c2"]); a.set_title(r.split)
        for i, v in enumerate([r.class0_no_purchase, r.class1_purchase]):
            a.text(i, v, f"{int(v)}", ha="center", va="bottom", fontsize=8)
    fig.tight_layout(); rec.figure(fig, "class_distribution", "Class distribution per split.")
    cm_models = [("C4.5-style (selected)", models[("c45", sel["c45"]["selected_variant"])]["dl"]),
                 ("CN2 (selected)", models[("cn2", sel["cn2"]["selected_variant"])]["dl"])]
    fig, ax = plt.subplots(1, 2, figsize=(7.5, 3.4))
    for a, (nm, dl) in zip(ax, cm_models):
        cmx = confusion(yte, dl.predict(Xte))
        a.imshow(cmx, cmap="Blues")
        for i in range(2):
            for j in range(2):
                a.text(j, i, cmx[i, j], ha="center", va="center", color="white" if cmx[i, j] > cmx.max() / 2 else "black")
        a.set_xticks([0, 1], ["pred 0", "pred 1"]); a.set_yticks([0, 1], ["true 0", "true 1"]); a.set_title(nm, fontsize=9)
    fig.tight_layout(); rec.figure(fig, "confusion_matrices_test", "Test confusion matrices (rows = true class, columns = predicted class; order 0, 1).")
    # ---------- explicit class balance (positive class = 1 = purchase in next 60 days) ----------
    n1 = int(ds[TARGET].sum()); n0 = int(len(ds) - n1)
    out["class_balance"] = {"positive_class": 1, "positive_meaning": "at least one positive purchase in [2011-09-01, 2011-10-31)",
                            "negative_class": 0, "class0_count": n0, "class1_count": n1,
                            "class0_pct": 100 * n0 / len(ds), "class1_pct": 100 * n1 / len(ds), "majority_class": 0 if n0 >= n1 else 1}
    # ---------- uncertainty on the locked test comparison (post-hoc analysis, not used for selection) ----------
    out["significance"] = _significance(yte, np.zeros(len(yte), int), models[("c45", sel["c45"]["selected_variant"])]["dl"].predict(Xte),
                                         models[("cn2", sel["cn2"]["selected_variant"])]["dl"].predict(Xte), seed)
    out["test_n"] = int(len(te))
    out["selected_models"] = {a: sel[a]["selected_variant"] for a in sel}
    out["simplified_summary"] = {a: {"n_rules": s.n_rules, "total_conditions": s.total_conditions} for a, s in simp.items()}
    out["_objects"] = {"pp": pp, "models": models, "simp": simp, "splits": (tr, va, te), "X": (Xtr, Xva, Xte), "y": (ytr, yva, yte)}
    return out


def _significance(y, base, p45, pcn, seed, B=2000):
    """Exact McNemar tests on paired correctness and paired-bootstrap 95% intervals (percentile) on the single test set.
    Customers are resampled; the models are NOT refitted, so this covers test-sampling uncertainty only."""
    from scipy.stats import binomtest
    n = len(y)
    def mcnemar(a, b):
        ca, cb = a == y, b == y
        only_a, only_b = int((ca & ~cb).sum()), int((~ca & cb).sum())
        tot = only_a + only_b
        pval = float(binomtest(only_a, tot, 0.5).pvalue) if tot else 1.0
        return {"only_first_correct": only_a, "only_second_correct": only_b, "p_value_exact_mcnemar": pval}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    preds = {"baseline": base, "c45": p45, "cn2": pcn}
    acc, f1 = {k: np.empty(B) for k in preds}, {k: np.empty(B) for k in preds}
    for b in range(B):
        yy = y[idx[b]]
        for k, pr in preds.items():
            m = metrics(yy, pr[idx[b]])
            acc[k][b], f1[k][b] = m["accuracy"], m["macro_f1"]
    ci = lambda v: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
    pt = {k: metrics(y, pr) for k, pr in preds.items()}
    out = {"method": "paired bootstrap over test customers (B=%d, seed %d) and exact McNemar test; models not refitted" % (B, seed), "n_test": int(n), "bootstrap_resamples": B}
    for k in preds:
        out[k] = {"accuracy": pt[k]["accuracy"], "accuracy_ci95": ci(acc[k]), "macro_f1": pt[k]["macro_f1"], "macro_f1_ci95": ci(f1[k])}
    for name, a, b in (("c45_minus_baseline", "c45", "baseline"), ("cn2_minus_baseline", "cn2", "baseline"), ("c45_minus_cn2", "c45", "cn2")):
        out[name] = {"accuracy_diff": pt[a]["accuracy"] - pt[b]["accuracy"], "accuracy_diff_ci95": ci(acc[a] - acc[b]),
                     "macro_f1_diff": pt[a]["macro_f1"] - pt[b]["macro_f1"], "macro_f1_diff_ci95": ci(f1[a] - f1[b]),
                     **mcnemar(preds[a], preds[b])}
    return out
