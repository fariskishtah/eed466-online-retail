#!/usr/bin/env python
"""Reproduce the whole EED466 Online Retail analysis.

    python run_project.py            # run all stages (downloads the raw file if missing)
    python run_project.py --tests    # additionally run the pytest suite and record its result in the manifest

Every stage_* function takes and updates a shared context dict, so the notebook can call them one by one.
"""
from __future__ import annotations
import argparse, datetime as dt, json, subprocess, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from src.reporting import ROOT, Recorder, load_config, sha256, versions
from src import data_loading as dl_
from src import preprocessing as pre
from src import olap, customer_features as cf, clustering as cl, association as assoc
from src.experiment import run_classification
from src.evaluation import confusion


# --------------------------------------------------------------------------------------------
def new_context(cfg=None) -> dict:
    cfg = cfg or load_config()
    return {"cfg": cfg, "rec": Recorder(cfg), "res": {}, "t0": time.time()}


def stage_data(ctx):
    cfg, rec, res = ctx["cfg"], ctx["rec"], ctx["res"]
    dl_.download_raw(cfg)
    raw = dl_.load_raw(cfg)
    ctx["raw"] = raw
    res["source"] = dl_.source_info(cfg, raw)
    rec.json(res["source"], "source_info", caption="Source, checksum, shape, date range.")
    rec.table(pd.DataFrame(dl_.DATA_DICTIONARY, columns=["attribute", "type", "description"]), "data_dictionary", "Data dictionary.")
    # --- quality audit ---
    audit = dl_.quality_audit(raw, cfg)
    res["audit"] = audit
    rec.json(audit, "quality_audit", caption="Raw-file quality audit.")
    miss = pd.DataFrame({"missing": audit["missing"], "missing_pct": audit["missing_pct"]}).reset_index(names="column")
    rec.table(miss, "missing_values", "Missing values per column.")
    dt_ = raw.dtypes.astype(str).reset_index(); dt_.columns = ["column", "pandas_dtype"]
    rec.table(dt_, "column_types", "Column data types as loaded.")
    res["duplicate_effect"] = dl_.duplicate_effect(raw)
    rec.json(res["duplicate_effect"], "duplicate_effect", caption="Effect of removing exact duplicates.")
    nm = dl_.nonmerch_evidence(raw, cfg)
    rec.table(nm, "nonmerch_codes", "Non-standard stock codes and whether they are excluded as non-merchandise.")
    # --- views ---
    ledger, purchases, identified, audit_tab = dl_.build_views(raw, cfg)
    ctx.update(ledger=ledger, purchases=purchases, identified=identified)
    rec.table(audit_tab, "cleaning_audit", "Sequential cleaning audit.")
    res["views"] = {"raw": len(raw), "ledger": len(ledger), "purchases": len(purchases), "identified": len(identified)}
    res["ledger_signed_total_gbp"] = float(ledger.LineAmount.sum())
    res["purchase_total_gbp"] = float(purchases.LineAmount.sum())
    res["cancellation_total_gbp"] = float(ledger.loc[ledger.IsCancellation, "LineAmount"].sum())
    res["nonpositive_noncancel_total_gbp"] = float(ledger.loc[~ledger.IsCancellation & ~((ledger.Quantity > 0) & (ledger.UnitPrice > 0)), "LineAmount"].sum())
    res["identified_customers"] = int(identified.CustomerID.nunique())
    res["purchase_nonmerch_total_gbp"] = float(purchases.loc[purchases.IsNonMerch, "LineAmount"].sum())
    # --- descriptions, outliers ---
    desc = dl_.description_lookup(raw)
    ctx["desc"] = desc
    rec.table(desc, "product_description_lookup", "Display description per StockCode (most frequent observed).")
    ot = dl_.outlier_table(purchases)
    rec.table(ot, "outlier_summary", "Quantile summary of Quantity, UnitPrice and LineAmount in view B.")
    top = dl_.top_outlier_lines(purchases)
    rec.table(top, "top_outlier_lines", "Largest invoice lines in the positive purchase view.")
    # do the largest lines get reversed by a cancellation of the same customer/quantity?
    canc = ledger[ledger.IsCancellation]
    rev = []
    for _, r in top.dropna(subset=["CustomerID"]).iterrows():
        hit = canc[(canc.CustomerID == r.CustomerID) & (canc.StockCode == r.StockCode) & (canc.Quantity == -r.Quantity)]
        rev.append({"InvoiceNo": r.InvoiceNo, "StockCode": r.StockCode, "Quantity": r.Quantity, "LineAmount": r.LineAmount,
                    "reversed_by_cancellation": bool(len(hit)), "cancellation_invoice": hit.InvoiceNo.iloc[0] if len(hit) else ""})
    rec.table(pd.DataFrame(rev), "outlier_reversals", "Whether the largest lines are reversed by a same-customer cancellation.")
    res["outlier_reversals"] = rev
    # repeated invoice/product pairs vs duplicates
    d = raw.drop_duplicates()
    g = d.groupby(["InvoiceNo", "StockCode"]).size()
    rep = g[g > 1].reset_index(name="lines").head(0)
    return ctx


def stage_preprocessing(ctx):
    cfg, rec, res = ctx["cfg"], ctx["rec"], ctx["res"]
    p, ident = ctx["purchases"], ctx["identified"]
    pc = cfg["preprocessing"]
    # sampling
    samp = pre.simple_random_sample(p, pc["sample_size"], cfg["seed"])
    cmp_ = pre.sample_vs_population(p, samp)
    rec.table(cmp_, "sampling_comparison", "Simple random sample (without replacement) vs population (positive purchase view).")
    res["sampling"] = {"population_rows": len(p), "sample_rows": len(samp), "seed": cfg["seed"], "replace": False,
                       "unique_rows_in_sample": int(samp.index.nunique())}
    # RFM (needed for discretisation / normalisation demos)
    rfm, ref = cf.build_rfm(ident)
    ctx["rfm"], ctx["ref_date"] = rfm, ref
    # discretisation on customer Monetary
    demo = pre.discretisation_demo(rfm.Monetary, pc["discretize_bins"])
    rec.table(demo["table"], "discretisation_monetary", "Equal-frequency vs equal-width bins for customer Monetary.")
    res["discretisation"] = {"requested_bins": demo["requested_bins"], "equal_frequency_bins_obtained": demo["equal_frequency_bins_obtained"],
                             "edges_equal_frequency": demo["edges_ef"].tolist(), "edges_equal_width": demo["edges_ew"].tolist()}
    fig, ax = plt.subplots(1, 2, figsize=(8.5, 3.2))
    for a, meth, col in zip(ax, ["equal-frequency", "equal-width"], ["#4c7fa6", "#c27a7a"]):
        t = demo["table"][demo["table"].method == meth]
        a.bar(t.bin.astype(str), t["count"], color=col); a.set_title(meth); a.set_xlabel("bin"); a.set_ylabel("customers")
        for i, v in enumerate(t["count"]):
            a.text(i, v, str(int(v)), ha="center", va="bottom", fontsize=8)
    fig.tight_layout(); rec.figure(fig, "discretisation_comparison", "Customer counts per bin: equal-frequency vs equal-width (Monetary).")
    # normalisation
    nd = pre.normalisation_demo(rfm, pc["demo_customers"])
    rec.table(nd, "normalisation_demo", "Min-Max and Z-score before/after for five customers.")
    rec.table(pre.TRANSFORMATION_MAP, "transformation_mapping", "Which transformed data feed which analysis.")
    return ctx


def stage_olap(ctx):
    cfg, rec, res = ctx["cfg"], ctx["rec"], ctx["res"]
    fact, dd, dp, dc, dco = olap.build_star(ctx["purchases"], ctx["desc"])
    f = olap.flat(fact, dd, dp, dco)
    ctx.update(fact=fact, f=f, dim_date=dd)
    rec.table(pd.DataFrame({"table": ["FactSales", "DimDate", "DimProduct", "DimCustomer", "DimCountry"],
                            "rows": [len(fact), len(dd), len(dp), len(dc), len(dco)]}), "star_schema_sizes", "Row counts of star-schema tables.")
    rec.table(dd.drop(columns=["Date"]).head(0), "dimdate_columns", "")  # column listing only (empty body)
    olap.plot_star_schema(rec)
    cov = olap.month_coverage(dd)
    rec.table(cov, "month_coverage", "Calendar coverage of each month in the data.")
    ex = olap.olap_examples(f, cfg)
    for k in ["slice", "dice", "rollup_month", "rollup_quarter", "rollup_year", "drill_month", "drill_day", "top_cells"]:
        rec.table(ex[k], f"olap_{k}", f"OLAP {k}.")
    res["olap_cells"] = {"base_cells_month_country_product": ex["base_cells"], "dense_cartesian_cells": ex["dense_cartesian_cells"],
                         "fact_rows": len(fact)}
    fd, tb = olap.olap_findings(f, cov)
    res["olap_findings"] = fd
    for k, v in tb.items():
        rec.table(v, f"finding_{k}", f"Finding table: {k}.")
    rec.json(fd, "olap_findings", caption="OLAP findings (numbers used in the report).")
    # figures
    m = tb["monthly"]
    fig, ax = plt.subplots(figsize=(9, 3.6))
    colors = ["#4c7fa6" if c else "#bbbbbb" for c in m.complete_month]
    bars = ax.bar(m.Month, m.sales_gbp / 1e6, color=colors)
    for b, c in zip(bars, m.complete_month):
        if not c:
            b.set_hatch("//")
    ax.set_ylabel("Positive purchase sales (GBP million)"); ax.tick_params(axis="x", rotation=45)
    last = m.iloc[-1]
    ax.annotate(f"partial: {int(last.calendar_days_covered)} of {int(last.days_in_month)} days", (len(m) - 1, last.sales_gbp / 1e6),
                xytext=(len(m) - 5.2, 1.45), arrowprops=dict(arrowstyle="->"), fontsize=8)
    ax.set_title("Monthly sales (grey hatched = incomplete month)")
    fig.tight_layout(); rec.figure(fig, "olap_monthly_sales", "Monthly positive purchase sales; December 2011 is incomplete.")
    t = tb["by_country"].head(11)
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
    ax[0].barh(t.Country[::-1], t.sales_gbp[::-1] / 1e3, color="#4c7fa6"); ax[0].set_xlabel("Sales (GBP thousand)"); ax[0].set_title("Top countries by sales")
    a = tb["aov_non_uk"]
    ax[1].barh(a.Country[::-1], a.aov_gbp[::-1], color="#c27a7a"); ax[1].set_xlabel("Average order value (GBP)")
    ax[1].set_title("Highest AOV, non-UK (>= 30 invoices)")
    fig.tight_layout(); rec.figure(fig, "olap_country", "Sales by country and average order value by country.")
    tp = tb["top_products"].iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.barh(tp.StockCode + " " + tp.Description.str.slice(0, 28), tp.sales_gbp / 1e3, color="#6a9f6a"); ax.set_xlabel("Sales (GBP thousand)")
    ax.set_title("Top 10 merchandise products by sales")
    fig.tight_layout(); rec.figure(fig, "olap_top_products", "Top ten merchandise products by positive purchase sales.")
    return ctx


def stage_clustering(ctx):
    cfg, rec, res = ctx["cfg"], ctx["rec"], ctx["res"]
    cc = cfg["clustering"]
    rfm = ctx["rfm"]
    res["rfm"] = {"customers": len(rfm), "reference_date": str(ctx["ref_date"].date()),
                  "last_purchase_date": str((ctx["ref_date"] - pd.Timedelta(days=1)).date()),
                  "scope": "identified positive purchases, 2010-12-01 to 2011-12-09 (December 2011 is partial)"}
    rec.processed(rfm, "customer_rfm")
    rec.table(cf.skew_table(rfm), "rfm_skewness", "Skewness of RFM before/after log1p.")
    cl.plot_rfm_hist(rfm, rec)
    Z, sc, Xlog = cf.transform_rfm(rfm)
    ctx["Z"] = Z
    rec.table(cf.distance_demo(rfm, Z, cc["distance_demo_customers"]), "distance_demo", "Euclidean and Manhattan distances between four customers.")
    sweep = cl.kmeans_sweep(Z, range(cc["k_range"][0], cc["k_range"][1] + 1), cc["n_init"], cfg["seed"])
    rec.table(sweep, "kmeans_sweep", "Inertia, silhouette and cluster sizes for k = 2..8.")
    k, note = cl.choose_k(sweep, cc["min_k_for_segmentation"], cc["min_cluster_share"])
    res["kmeans"] = {"k": k, "selection_note": note, "n_init": cc["n_init"], "random_state": cfg["seed"], "silhouette_computed_on": "all customers (no sampling)"}
    cl.plot_selection(sweep, k, rec)
    km = cl.fit_final(Z, k, cc["n_init"], cfg["seed"])
    prof = cl.profile_clusters(rfm, km.labels_)
    names = cl.label_segments(prof)
    prof["segment_label"] = prof.cluster.map(names)
    rec.table(prof, "cluster_profile", "Cluster profiles in original RFM units.")
    res["segments"] = {int(c): n for c, n in names.items()}
    res["kmeans"]["silhouette_final"] = float(sweep.loc[sweep.k == k, "silhouette"].iloc[0])
    out = rfm.copy(); out["cluster"] = km.labels_; out["segment_label"] = out.cluster.map(names)
    rec.processed(out, "customer_segments")
    # sensitivity to extreme customers: refit without top-1% monetary customers
    keep = rfm.Monetary <= rfm.Monetary.quantile(0.99)
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler
    Zs = StandardScaler().fit_transform(np.log1p(rfm.loc[keep, ["Recency", "Frequency", "Monetary"]].to_numpy(float)))
    kms = KMeans(n_clusters=k, n_init=cc["n_init"], random_state=cfg["seed"]).fit(Zs)
    from sklearn.metrics import adjusted_rand_score
    res["kmeans"]["sensitivity_ari_without_top1pct_monetary"] = float(adjusted_rand_score(km.labels_[keep.to_numpy()], kms.labels_))
    res["kmeans"]["sensitivity_customers_removed"] = int((~keep).sum())
    # raw-scale (unscaled, unlogged) contrast: what happens without transformation
    km_raw = KMeans(n_clusters=k, n_init=cc["n_init"], random_state=cfg["seed"]).fit(rfm[["Recency", "Frequency", "Monetary"]].to_numpy(float))
    res["kmeans"]["raw_scale_min_cluster_size"] = int(np.bincount(km_raw.labels_).min())
    res["kmeans"]["raw_scale_ari_vs_final"] = float(adjusted_rand_score(km.labels_, km_raw.labels_))
    # PCA extension
    comp, var, load = cl.pca_extension(Z, km.labels_, cfg["seed"])
    rec.table(var, "pca_explained_variance", "PCA explained variance.")
    rec.table(load, "pca_loadings", "PCA loadings.")
    cl.plot_pca(comp, km.labels_, names, var, rec)
    res["pca"] = {"pc1": float(var.explained_variance_ratio[0]), "pc2": float(var.explained_variance_ratio[1]),
                  "cum_2": float(var.cumulative[1]), "cum_3": float(var.cumulative[2])}
    # segment profile figure
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    x = np.arange(len(prof)); w = 0.38
    ax.bar(x - w / 2, prof.customer_share_pct, w, label="% of customers", color="#7aa6c2")
    ax.bar(x + w / 2, prof.sales_share_pct, w, label="% of sales", color="#c27a7a")
    ax.set_xticks(x, [f"{c}: {names[c]}" for c in prof.cluster], rotation=15, ha="right", fontsize=8); ax.legend(); ax.set_ylabel("%")
    fig.tight_layout(); rec.figure(fig, "cluster_shares", "Customer share and sales share per K-means segment.")
    return ctx


def stage_classification(ctx):
    out = run_classification(ctx["cfg"], ctx["identified"], ctx["rec"])
    ctx["clf"] = out
    ctx["res"]["classification"] = {k: v for k, v in out.items() if not k.startswith("_")}
    ctx["rec"].json(ctx["res"]["classification"], "classification", caption="Classification results (all numbers).")
    return ctx


def stage_association(ctx):
    cfg, rec, res = ctx["cfg"], ctx["rec"], ctx["res"]
    a = cfg["association"]
    M, inv, items, st = assoc.build_baskets(ctx["purchases"])
    ctx.update(M=M, items=items)
    sizes, sstats = assoc.basket_size_table(M)
    rec.table(sizes, "basket_size_distribution", "Distribution of basket sizes (distinct merchandise products per invoice).")
    fi, rules = assoc.mine(M, items, a["min_support"], a["min_confidence"], a["max_len"])
    d = dict(zip(ctx["desc"].StockCode, ctx["desc"].Description))
    sel = assoc.select_rules(rules, d, M, items, a["top_rules"], a["min_lift_for_showcase"], M.shape[0])
    rec.table(sel, "association_top_rules", "Selected association rules.")
    rec.table(rules.assign(antecedents=rules.antecedents.apply(lambda s: "|".join(sorted(s))),
                           consequents=rules.consequents.apply(lambda s: "|".join(sorted(s))))[
        ["antecedents", "consequents", "support", "confidence", "lift"]].sort_values("lift", ascending=False), "association_all_rules", "All rules above thresholds.")
    # threshold sensitivity (counts only)
    sens = []
    for ms in [0.02, 0.015, 0.01]:
        f2 = fi[fi.support >= ms]
        r2 = rules[(rules.support >= ms)]
        sens.append({"min_support": ms, "frequent_itemsets": len(f2), "rules_conf_ge_0.5": len(r2)})
    rec.table(pd.DataFrame(sens), "association_threshold_counts", "Itemset and rule counts for candidate minimum supports.")
    # manual verification of 3 selected rules directly from basket counts
    idx = {c: i for i, c in enumerate(items)}
    ver = []
    n = M.shape[0]
    for _, r in sel.head(3).iterrows():
        A, C = tuple(r.antecedent_codes.split("|")), tuple(r.consequent_codes.split("|"))
        nA, nC, nAC = (assoc.direct_counts(M, idx, t) for t in (A, C, A + C))
        m = assoc.rule_metrics_from_counts(n, nA, nC, nAC)
        ver.append({"antecedent": "|".join(A), "consequent": "|".join(C), "n_baskets": n, "n_A": nA, "n_C": nC, "n_A_and_C": nAC,
                    "support_manual": m["support"], "support_mlxtend": r.support, "confidence_manual": m["confidence"],
                    "confidence_mlxtend": r.confidence, "lift_manual": m["lift"], "lift_mlxtend": r.lift,
                    "match": bool(np.allclose([m["support"], m["confidence"], m["lift"]], [r.support, r.confidence, r.lift]))})
    ver = pd.DataFrame(ver)
    rec.table(ver, "association_manual_verification", "Association metrics recomputed directly from basket counts.")
    res["association"] = {**st, "basket_stats": sstats, "min_support": a["min_support"], "min_support_baskets": int(np.ceil(a["min_support"] * n)),
                          "min_confidence": a["min_confidence"], "max_len": a["max_len"], "frequent_itemsets": len(fi),
                          "itemsets_by_length": {int(k): int(v) for k, v in fi.length.value_counts().sort_index().items()},
                          "rules": len(rules), "showcase_rules": len(sel), "manual_check_all_match": bool(ver["match"].all()),
                          "single_item_baskets_in_denominator": True}
    fig, ax = plt.subplots(figsize=(6.2, 4))
    sc_ = ax.scatter(rules.support, rules.confidence, c=rules.lift, s=14, cmap="viridis", alpha=0.8)
    plt.colorbar(sc_, label="lift"); ax.set_xlabel("support"); ax.set_ylabel("confidence"); ax.set_title(f"{len(rules)} rules (support >= {a['min_support']}, confidence >= {a['min_confidence']})")
    fig.tight_layout(); rec.figure(fig, "association_scatter", "Support, confidence and lift of all mined rules.")
    return ctx


# --------------------------------------------------------------------------------------------
def verify(ctx) -> dict:
    """Programmatic consistency checks; results go into the manifest."""
    res, f, clf = ctx["res"], ctx["f"], ctx["clf"]
    raw, ledger, purchases, identified = ctx["raw"], ctx["ledger"], ctx["purchases"], ctx["identified"]
    audit = pd.read_csv(ROOT / ctx["cfg"]["paths"]["tables"] / "cleaning_audit.csv")
    ch = {}
    rem = audit.set_index("step").rows_removed_at_step
    ch["views_reconcile_raw_to_B"] = bool(len(raw) - rem["Remove exact duplicate rows"] - rem["Remove cancellation invoices (prefix C)"]
                                         - rem["Remove Quantity <= 0 (non-C)"] - rem["Remove UnitPrice <= 0"] == len(purchases))
    ch["views_reconcile_B_to_C"] = bool(len(purchases) - rem["Remove missing CustomerID"] == len(identified))
    ch["olap_fact_total_equals_view_B"] = bool(np.isclose(ctx["fact"].LineAmount.sum(), purchases.LineAmount.sum()))
    ch["olap_country_cube_total_equals_view_B"] = bool(np.isclose(olap.cube(f, ["Country"]).sales_gbp.sum(), purchases.LineAmount.sum()))
    ch["olap_month_cube_total_equals_view_B"] = bool(np.isclose(olap.cube(f, ["Month"]).sales_gbp.sum(), purchases.LineAmount.sum()))
    g = olap.cube(f, ["Country"])
    ch["aov_is_sales_over_distinct_invoices"] = bool(np.allclose(g.aov_gbp, g.sales_gbp / g.invoices) and (g.invoices.sum() == f.InvoiceNo.nunique()))
    pc = olap.cube(f, ["StockCode"])
    ch["product_level_invoice_counts_not_additive"] = bool(pc.invoices.sum() > f.InvoiceNo.nunique())
    info = clf["dataset_info"]
    ch["features_use_only_pre_outcome_rows"] = bool(pd.Timestamp(info["obs_max_timestamp"]) < pd.Timestamp(ctx["cfg"]["classification"]["outcome_start"]))
    ch["outcome_rows_inside_window"] = bool(pd.Timestamp(info["outcome_min_timestamp"]) >= pd.Timestamp(ctx["cfg"]["classification"]["outcome_start"])
                                            and pd.Timestamp(info["outcome_max_timestamp"]) < pd.Timestamp(ctx["cfg"]["classification"]["outcome_end_exclusive"]))
    ch["outcome_window_covered_by_data"] = bool(info["outcome_window_covered_by_data"]) and info["outcome_window_days"] == 60
    tr, va, te = clf["_objects"]["splits"]
    ids = [set(x.CustomerID) for x in (tr, va, te)]
    ch["no_customer_overlap_between_splits"] = not (ids[0] & ids[1] or ids[0] & ids[2] or ids[1] & ids[2])
    ch["splits_cover_all_eligible_customers"] = bool(len(tr) + len(va) + len(te) == info["eligible_customers"])
    pp = clf["_objects"]["pp"]
    ch["preprocessing_fitted_on_train_only"] = bool(np.allclose(pp.medians_.to_numpy(), tr[pp.features].median().to_numpy()))
    cmp_ = pd.DataFrame(clf["comparison"])
    Xte_, yte_ = clf["_objects"]["X"][2], clf["_objects"]["y"][2]
    from src.evaluation import metrics as _m
    same = True
    for algo, v in clf["selected_models"].items():
        dl = clf["_objects"]["models"][(algo, v)]["dl"]
        row = cmp_[(cmp_.split == "test") & (cmp_.model == ("C4.5-style" if algo == "c45" else "CN2 (Orange)")) & cmp_.variant.str.startswith(v)].iloc[0]
        mm = _m(yte_, dl.predict(Xte_))
        same &= bool(row.n == len(te) and row.tp == mm["tp"] and row.fp == mm["fp"] and row.tn == mm["tn"] and row.fn == mm["fn"])
    ch["both_classifiers_scored_on_identical_test_customers"] = bool(same and set(te.CustomerID) == set(clf["_objects"]["splits"][2].CustomerID))
    t = cmp_[(cmp_.split == "test")]
    ch["confusion_totals_equal_test_size"] = bool(((t.tn + t.fp + t.fn + t.tp) == len(te)).all())
    o = clf["oversampling"]
    ch["oversampling_only_changes_train"] = bool(o["validation_counts_unchanged"] == np.bincount(va.repeat_60d).tolist()
                                                 and o["test_counts_unchanged"] == np.bincount(te.repeat_60d).tolist()
                                                 and sum(o["train_original_counts"]) == len(tr))
    ch["association_metrics_match_direct_counts"] = bool(res["association"]["manual_check_all_match"])
    refs = [i for i in ctx["rec"].items]
    ch["all_registered_outputs_exist"] = all((ROOT / i["path"]).exists() for i in refs)
    return ch


def write_manifest(ctx, checks, tests=None):
    cfg, res = ctx["cfg"], ctx["res"]
    rec = ctx["rec"]
    man = {
        "run_timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "runtime_seconds": round(time.time() - ctx["t0"], 1),
        "data_sha256": res["source"]["sha256"], "data_source": res["source"]["source_url"], "data_doi": res["source"]["doi"],
        "versions": versions(), "config": cfg, "seeds": {"global": cfg["seed"], "kmeans": cfg["seed"], "split": cfg["seed"], "sampling": cfg["seed"], "oversampling": cfg["seed"], "pca": cfg["seed"]},
        "shapes": {"raw": [res["views"]["raw"], 8], **{k: v for k, v in res["views"].items() if k != "raw"},
                   "rfm_customers": res["rfm"]["customers"], "eligible_classification_customers": res["classification"]["dataset_info"]["eligible_customers"],
                   "association_baskets_x_products": [res["association"]["eligible_baskets"], res["association"]["distinct_products"]]},
        "selected_parameters": {"kmeans_k": res["kmeans"]["k"], "classification": res["classification"]["selected_params"],
                                "selected_variants": res["classification"]["selected_models"],
                                "association": {k: cfg["association"][k] for k in ("min_support", "min_confidence", "max_len")}},
        "verification": {"programmatic_checks": checks, "all_passed": bool(all(checks.values())),
                         "pytest": tests or "not run in this invocation (use --tests)"},
        "outputs": rec.items,
    }
    p = ROOT / cfg["paths"]["manifest"]
    p.write_text(json.dumps(man, indent=2, default=str))
    return man


def run_all(with_tests=False):
    ctx = new_context()
    for stage in (stage_data, stage_preprocessing, stage_olap, stage_clustering, stage_classification, stage_association):
        t = time.time(); stage(ctx); print(f"[{stage.__name__}] {time.time() - t:.1f}s")
    checks = verify(ctx)
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    tests = None
    if with_tests:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"], cwd=ROOT, capture_output=True, text=True)
        tests = {"returncode": r.returncode, "summary": r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:]}
        print(r.stdout[-600:])
    ctx["rec"].json({k: v for k, v in ctx["res"].items()}, "all_results", caption="All computed results used by the report.")
    man = write_manifest(ctx, checks, tests)
    print("manifest written; all programmatic checks passed:", man["verification"]["all_passed"])
    return ctx


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", action="store_true", help="also run pytest and record the result")
    run_all(ap.parse_args().tests)
