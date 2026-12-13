"""Classification experiment (report sections 6-8).

Steps:
  1. Build the customer dataset (features before the cutoff, label = purchase in the next 60 days).
  2. Stratified 60/20/20 split into train / validation / test.
  3. Class-imbalance check (minority share vs the threshold in config.yaml).
  4. C4.5-style tree: choose min_leaf on validation, prune on validation, extract rules.
  5. CN2 (Orange): choose min_cover and max rule length on validation.
  6. Simplify the rules of both models (validation only).
  7. Evaluate everything ONCE on the test set and save tables, rules and figures.
"""
from __future__ import annotations
import pandas as pd
import matplotlib.pyplot as plt
from .classification_dataset import FEATURES, TARGET, TrainPreprocessor, build_dataset, stratified_split
from .c45 import C45Tree, tree_to_decision_list, plot_tree
from .cn2_model import CN2Model
from .evaluation import metrics, majority_baseline, confusion
from .rule_simplification import simplify

METRIC_COLS = ["n", "accuracy", "macro_f1", "balanced_accuracy", "precision_pos", "recall_pos", "f1_pos", "tn", "fp", "fn", "tp"]
NAMES = {"c45": "C4.5-style", "cn2": "CN2 (Orange)"}


def result_row(model, variant, split, m, dl=None, n_rules=None):
    """One row of the model comparison table."""
    r = {"model": model, "variant": variant, "split": split, **{k: m[k] for k in METRIC_COLS}}
    if dl is not None:
        r["n_rules"] = n_rules if n_rules is not None else dl.n_rules
        r["total_conditions"] = dl.total_conditions
        r["mean_rule_length"] = dl.total_conditions / max(dl.n_rules, 1)
    return r


def tune_c45(c, Xtr, ytr, Xva, yva, grid):
    """Try every min_leaf; prune each tree on validation; keep the best validation macro-F1
    (ties -> fewer leaves -> smaller min_leaf)."""
    best = None
    for ml in c["min_leaf_grid"]:
        tree = C45Tree(min_leaf=ml, max_depth=c["max_depth"], mdl_penalty=c["mdl_numeric_penalty"]).fit(Xtr, ytr)
        leaves_unpruned = tree.n_leaves()
        f1_unpruned = metrics(yva, tree.predict(Xva))["macro_f1"]
        tree.prune_rep(Xva, yva)
        m = metrics(yva, tree.predict(Xva))
        grid.append({"algorithm": "C4.5-style", "variant": "original", "min_leaf": ml, "max_len": "", "min_cover": "",
                     "leaves_unpruned": leaves_unpruned, "val_macro_f1_unpruned": f1_unpruned,
                     "leaves_pruned": tree.n_leaves(), "val_macro_f1": m["macro_f1"], "val_accuracy": m["accuracy"]})
        key = (-round(m["macro_f1"], 4), tree.n_leaves(), ml)
        if best is None or key < best[0]:
            best = (key, ml, tree)
    _, ml, tree = best
    return tree, {"min_leaf": ml, "max_depth": c["max_depth"]}


def tune_cn2(c, pp, Xtr, ytr, Xva, yva, grid):
    """Try every (min_cover, max_len); keep the best validation macro-F1 (ties -> fewer conditions)."""
    best = None
    for mc in c["min_cover_grid"]:
        for L in c["max_len_grid"]:
            model = CN2Model(pp, c["beam_width"], mc, L, c["evaluator"], c["significance_alpha"]).fit(Xtr, ytr)
            dl = model.decision_list()
            m = metrics(yva, dl.predict(Xva))
            grid.append({"algorithm": "CN2 (Orange)", "variant": "original", "min_leaf": "", "max_len": L, "min_cover": mc,
                         "leaves_unpruned": "", "val_macro_f1_unpruned": "", "leaves_pruned": dl.n_rules,
                         "val_macro_f1": m["macro_f1"], "val_accuracy": m["accuracy"]})
            key = (-round(m["macro_f1"], 4), dl.total_conditions, mc, L)
            if best is None or key < best[0]:
                best = (key, mc, L, model)
    _, mc, L, model = best
    return model, {"min_cover": mc, "max_rule_length": L, "beam_width": c["beam_width"],
                   "quality": c["evaluator"], "alpha": c["significance_alpha"]}


def run_classification(cfg: dict, identified: pd.DataFrame, rec) -> dict:
    c = cfg["classification"]
    out: dict = {}

    # ---------- 1-2. dataset and split ----------
    ds, info = build_dataset(identified, c["cutoff_date"], c["outcome_start"], c["outcome_end_exclusive"], c["recent_window_days"])
    out["dataset_info"] = info
    tr, va, te = stratified_split(ds, c["split"], cfg["seed"])
    split_tab = []
    for name, d in (("train", tr), ("validation", va), ("test", te)):
        n1 = int(d[TARGET].sum())
        split_tab.append({"split": name, "customers": len(d), "class0_no_purchase": len(d) - n1, "class1_purchase": n1,
                          "class0_pct": 100 * (len(d) - n1) / len(d), "class1_pct": 100 * n1 / len(d)})
    split_tab = pd.DataFrame(split_tab)
    rec.table(split_tab, "class_distribution_by_split", "Target class distribution per split.")
    ds_out = pd.concat([tr.assign(split="train"), va.assign(split="validation"), te.assign(split="test")])
    rec.processed(ds_out.sort_values("CustomerID"), "classification_dataset")

    # ---------- 3. class-imbalance check ----------
    minority_share = float(min(ds[TARGET].mean(), 1 - ds[TARGET].mean()))
    thr = c["imbalance_minority_share_threshold"]
    out["imbalance"] = {"minority_share": minority_share, "criterion": f"minority-class share < {thr:.0%}",
                        "meaningful_imbalance": bool(minority_share < thr),
                        "majority_to_minority_ratio": float((1 - minority_share) / minority_share)}

    # medians and CN2 bin edges are learned on TRAIN only
    pp = TrainPreprocessor(FEATURES, c["cn2"]["bins"]).fit(tr)
    Xtr, Xva, Xte, Xall = pp.transform(tr), pp.transform(va), pp.transform(te), pp.transform(ds)
    ytr, yva, yte, yall = (d[TARGET].to_numpy(int) for d in (tr, va, te, ds))
    out["train_medians"] = pp.medians_.to_dict()
    out["bin_edges"] = {f: [float(v) for v in e] for f, e in pp.edges_.items()}
    rec.table(pd.DataFrame([{"feature": f, "bin_edges_train_equal_frequency": ", ".join(f"{v:.6g}" for v in e)} for f, e in pp.edges_.items()]),
              "cn2_bin_edges", "Equal-frequency bin edges learned on the training split (used by CN2).")
    maj_val, maj_test = majority_baseline(ytr, yva), majority_baseline(ytr, yte)
    out["majority_baseline"] = {"validation": maj_val, "test": maj_test}

    # ---------- 4-5. train and tune both models on validation ----------
    grid = []
    tree, c45_params = tune_c45(c["c45"], Xtr, ytr, Xva, yva, grid)
    cn2, cn2_params = tune_cn2(c["cn2"], pp, Xtr, ytr, Xva, yva, grid)
    rec.table(pd.DataFrame(grid), "tuning_grid_validation", "Validation macro-F1 for every hyper-parameter setting.")
    dls = {"c45": tree_to_decision_list(tree, Xtr, ytr), "cn2": cn2.decision_list()}
    # sanity checks: the exported rules give exactly the same predictions as the models
    assert (dls["c45"].predict(Xte) == tree.predict(Xte)).all() and (dls["c45"].predict(Xva) == tree.predict(Xva)).all()
    assert (dls["cn2"].predict(Xte) == cn2.predict_orange(Xte)).all() and (dls["cn2"].predict(Xva) == cn2.predict_orange(Xva)).all()
    n_rules = {"c45": tree.n_leaves(), "cn2": dls["cn2"].n_rules}
    out["selected_params"] = {"c45_original": c45_params, "cn2_original": cn2_params}

    # ---------- 6. rule simplification (train + validation only) ----------
    sc = c["simplification"]
    simp, logs = {}, []
    for algo in ("c45", "cn2"):
        simp[algo], log = simplify(dls[algo], Xtr, ytr, Xva, yva, sc["max_rules_per_model"], sc["max_val_macro_f1_drop"])
        if len(log):
            log.insert(0, "algorithm", "C4.5-style" if algo == "c45" else "CN2")
            logs.append(log)
    rec.table(pd.concat(logs, ignore_index=True) if logs else pd.DataFrame(), "rule_simplification_log",
              "Accepted rule simplifications (whole-list validation check).")

    # ---------- 7. evaluation (test labels are used only here) ----------
    rows = []
    for split, base in (("validation", maj_val), ("test", maj_test)):
        rows.append({"model": "Majority baseline", "variant": "train majority class", "split": split, **{k: base[k] for k in METRIC_COLS}})
    for algo in ("c45", "cn2"):
        for split, X_, y_ in (("validation", Xva, yva), ("test", Xte, yte)):
            rows.append(result_row(NAMES[algo], "original  [selected]", split, metrics(y_, dls[algo].predict(X_)), dls[algo], n_rules[algo]))
    for algo in ("c45", "cn2"):
        for split, X_, y_ in (("validation", Xva, yva), ("test", Xte, yte)):
            rows.append(result_row(NAMES[algo], "selected + simplified rules", split, metrics(y_, simp[algo].predict(X_)), simp[algo]))
    comp = pd.DataFrame(rows)
    rec.table(comp, "model_comparison", "Validation and test performance of all locked variants.")
    out["comparison"] = comp.to_dict("records")

    # ---------- rule files (coverage/precision per split) ----------
    for algo in ("c45", "cn2"):
        dl, sdl = dls[algo], simp[algo]
        parts = [dl.table(Xtr, ytr, "train_original"), dl.table(Xva, yva, "validation"), dl.table(Xte, yte, "test"), dl.table(Xall, yall, "all_eligible_customers")]
        rec.table(pd.concat(parts, ignore_index=True), f"{algo}_rules_original", f"{algo} selected rules with coverage/precision.")
        parts = [sdl.table(Xtr, ytr, "train_original"), sdl.table(Xva, yva, "validation"), sdl.table(Xte, yte, "test")]
        rec.table(pd.concat(parts, ignore_index=True), f"{algo}_rules_simplified", f"{algo} simplified rules.")
        txt = f"# {algo.upper()} selected rules (variant: original); class 1 = purchase in next 60 days\n"
        txt += "# coverage/precision are on the ORIGINAL (not resampled) training customers\n\n"
        for _, r in dl.table(Xtr, ytr, "train").iterrows():
            txt += f"{r['order']:>2}. {r['rule']}\n    raw_cov={r['raw_coverage']} eff_cov={r['effective_coverage']} raw_prec={r['raw_precision']:.3f} eff_prec={r['effective_precision']:.3f}\n"
        rec.text(txt, f"{algo}_rules.txt", "rules")
        txt = f"# {algo.upper()} simplified rules\n"
        for _, r in sdl.table(Xtr, ytr, "train").iterrows():
            txt += f"{r['order']:>2}. {r['rule']}\n    raw_cov={r['raw_coverage']} eff_cov={r['effective_coverage']} raw_prec={r['raw_precision']:.3f}\n"
        rec.text(txt, f"{algo}_rules_simplified.txt", "rules")
    rec.text(tree.export_text(), "c45_tree.txt", "rules")
    plot_tree(tree, rec)
    out["c45_tree"] = {"leaves": tree.n_leaves(), "depth": tree.depth(), "root_feature": tree.root_.feature}
    root = tree.root_   # root split, used in the report to show gain and gain ratio
    out["root_split_example"] = {"feature": root.feature, "threshold": root.threshold, "parent_counts": root.counts.tolist(),
                                 "gain": root.gain, "gain_ratio": root.gain_ratio}

    # ---------- figures ----------
    fig, ax = plt.subplots(1, 3, figsize=(10, 3.2))
    fig.suptitle("Class distribution (1 = purchase in next 60 days)", fontsize=10)
    for a, (_, r) in zip(ax, split_tab.iterrows()):
        a.bar(["0", "1"], [r.class0_no_purchase, r.class1_purchase], color=["#c27a7a", "#7aa6c2"]); a.set_title(r.split)
        for i, v in enumerate([r.class0_no_purchase, r.class1_purchase]):
            a.text(i, v, f"{int(v)}", ha="center", va="bottom", fontsize=8)
    fig.tight_layout(); rec.figure(fig, "class_distribution", "Class distribution per split.")
    fig, ax = plt.subplots(1, 2, figsize=(7.5, 3.4))
    for a, (title, dl) in zip(ax, [("C4.5-style (selected)", dls["c45"]), ("CN2 (selected)", dls["cn2"])]):
        cmx = confusion(yte, dl.predict(Xte))
        a.imshow(cmx, cmap="Blues")
        for i in range(2):
            for j in range(2):
                a.text(j, i, cmx[i, j], ha="center", va="center", color="white" if cmx[i, j] > cmx.max() / 2 else "black")
        a.set_xticks([0, 1], ["pred 0", "pred 1"]); a.set_yticks([0, 1], ["true 0", "true 1"]); a.set_title(title, fontsize=9)
    fig.tight_layout(); rec.figure(fig, "confusion_matrices_test", "Test confusion matrices (rows = true class, columns = predicted class; order 0, 1).")

    # ---------- summary numbers ----------
    n1 = int(ds[TARGET].sum()); n0 = int(len(ds) - n1)
    out["class_balance"] = {"positive_class": 1, "positive_meaning": "at least one positive purchase in [2011-09-01, 2011-10-31)",
                            "negative_class": 0, "class0_count": n0, "class1_count": n1,
                            "class0_pct": 100 * n0 / len(ds), "class1_pct": 100 * n1 / len(ds), "majority_class": 0 if n0 >= n1 else 1}
    out["test_n"] = int(len(te))
    out["selected_models"] = {"c45": "original", "cn2": "original"}
    out["simplified_summary"] = {a: {"n_rules": s.n_rules, "total_conditions": s.total_conditions} for a, s in simp.items()}
    out["_objects"] = {"pp": pp, "dls": dls, "simp": simp, "splits": (tr, va, te), "X": (Xtr, Xva, Xte), "y": (ytr, yva, yte)}
    return out
