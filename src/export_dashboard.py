"""Export compact, aggregate, public-safe JSON for the frontend.

    python -m src.export_dashboard

Reads the saved pipeline outputs (outputs/, data/processed/) and, for the OLAP cube and PCA sample, the
raw workbook cache. Writes ONLY aggregates into frontend/public/data/ and verified documents into
frontend/public/downloads/. It never writes CustomerID values, customer-level records, raw invoices,
the raw XLSX, serialised models or environment files; `assert_public_safe` re-checks every file.
"""
from __future__ import annotations
import datetime as dt
import hashlib, json, math, re, shutil
from pathlib import Path
import numpy as np
import pandas as pd

from .reporting import ROOT, load_config, versions
from . import data_loading as dl_, olap, clustering as cl, customer_features as cf

OUT = ROOT / "outputs"
FE = ROOT / "frontend"
DATA = FE / "public" / "data"
DOWN = FE / "public" / "downloads"
N_PRODUCTS = 100          # single-product cube: top products by merchandise sales
PCA_SAMPLE = 1000         # deterministic anonymised PCA sample


# ------------------------------------------------------------------ helpers
def clean(o, nd=6):
    """Recursively convert to JSON-safe values: numpy -> python, NaN/Inf -> None, floats rounded."""
    if isinstance(o, dict):
        return {str(k): clean(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v, nd) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else round(v, nd)
    if isinstance(o, (pd.Timestamp, dt.date, dt.datetime)):
        return str(o)
    if o is pd.NA:
        return None
    return o


def table(name, cols=None, nd=6):
    df = pd.read_csv(OUT / "tables" / f"{name}.csv")
    if cols:
        df = df[cols]
    return clean(df.astype(object).where(df.notna(), None).to_dict("records"), nd)


def write(name, obj):
    DATA.mkdir(parents=True, exist_ok=True)
    p = DATA / name
    p.write_text(json.dumps(clean(obj), separators=(",", ":"), allow_nan=False))
    return p


def J(name, folder="metrics"):
    return json.loads((OUT / folder / f"{name}.json").read_text())


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ------------------------------------------------------------------ builders
def build_olap(cfg):
    raw = dl_.load_raw(cfg)
    _, purchases, _, _ = dl_.build_views(raw, cfg)
    desc = dl_.description_lookup(raw)
    fact, dd, dp, dc, dco = olap.build_star(purchases, desc)
    f = olap.flat(fact, dd, dp, dco)
    # invoice additivity over time/country (each invoice sits in exactly one day and one country)
    per_inv = f.groupby("InvoiceNo").agg(days=("Day", "nunique"), countries=("Country", "nunique"))
    additive = bool((per_inv.days.max() == 1) and (per_inv.countries.max() == 1))
    assert additive, "invoice counts would not be additive over day/country"
    days = sorted(f.Day.unique()); countries = sorted(f.Country.unique())
    di, ci = {d: i for i, d in enumerate(days)}, {c: i for i, c in enumerate(countries)}
    base = olap.cube(f, ["Day", "Country"])
    all_rows = [[di[r.Day], ci[r.Country], round(r.sales_gbp, 2), int(r.quantity), int(r.invoices)] for r in base.itertuples()]
    # single-product cube (merchandise only), top products by sales
    mm = f[f.IsMerchandise]
    prod = olap.cube(mm, ["StockCode", "Description"]).sort_values("sales_gbp", ascending=False).head(N_PRODUCTS)
    products = [{"code": r.StockCode, "name": r.Description, "sales_gbp": round(r.sales_gbp, 2), "quantity": int(r.quantity), "invoices": int(r.invoices)} for r in prod.itertuples()]
    pi = {p["code"]: i for i, p in enumerate(products)}
    pc = olap.cube(mm[mm.StockCode.isin(pi)], ["StockCode", "Day", "Country"])
    prod_rows = [[pi[r.StockCode], di[r.Day], ci[r.Country], round(r.sales_gbp, 2), int(r.quantity), int(r.invoices)] for r in pc.itertuples()]
    totals = {"sales_gbp": round(float(f.LineAmount.sum()), 2), "quantity": int(f.Quantity.sum()), "invoices": int(f.InvoiceNo.nunique()),
              "merch_sales_gbp": round(float(mm.LineAmount.sum()), 2)}
    # reconciliation of the exported cube back to the source view
    rec = {"all_cube_sales_equals_view_B": bool(abs(sum(r[2] for r in all_rows) - float(purchases.LineAmount.sum())) < 1.0),
           "all_cube_invoices_equals_distinct_invoices": bool(sum(r[4] for r in all_rows) == int(purchases.InvoiceNo.nunique())),
           "product_cube_sales_equals_sum_top_products": bool(abs(sum(r[3] for r in prod_rows) - sum(p["sales_gbp"] for p in products)) < 1.0),
           "invoice_additive_over_day_and_country": additive,
           "invoice_additive_across_products": False}
    assert rec["all_cube_sales_equals_view_B"] and rec["all_cube_invoices_equals_distinct_invoices"] and rec["product_cube_sales_equals_sum_top_products"]
    cov = olap.month_coverage(dd)
    ex = {k: table(f"olap_{k}") for k in ["slice", "dice", "rollup_quarter", "rollup_year", "drill_month", "drill_day"]}
    ex["rollup_month"] = table("olap_rollup_month")
    obj = {"days": days, "countries": countries, "all_products_columns": ["day_idx", "country_idx", "sales_gbp", "quantity", "invoices"], "all_products": all_rows,
           "products": products, "product_columns": ["product_idx", "day_idx", "country_idx", "sales_gbp", "quantity", "invoices"], "product_rows": prod_rows,
           "month_coverage": clean(cov.to_dict("records")), "totals": totals, "reconciliation": rec, "examples": ex,
           "star_schema": {"fact": {"name": "FactSales", "columns": ["InvoiceNo (degenerate)", "DateKey", "ProductKey", "CustomerKey", "CountryKey", "Quantity", "UnitPrice", "LineAmount"], "rows": len(fact)},
                           "dimensions": [{"name": "DimDate", "columns": ["DateKey", "Year", "Quarter", "Month", "Day", "DayOfWeek"], "rows": len(dd), "hierarchy": "Year > Quarter > Month > Day"},
                                          {"name": "DimProduct", "columns": ["ProductKey", "StockCode", "Description", "IsMerchandise"], "rows": len(dp), "hierarchy": "StockCode (no invented categories)"},
                                          {"name": "DimCustomer", "columns": ["CustomerKey", "CustomerID (not published)", "Unknown member key 0"], "rows": len(dc), "hierarchy": "customer"},
                                          {"name": "DimCountry", "columns": ["CountryKey", "Country"], "rows": len(dco), "hierarchy": "Country (no State/City in data)"}]},
           "scope": {"all_products": "All lines of the positive purchase view B (merchandise plus postage/fees), any combination of countries and dates.",
                     "single_product": f"One product at a time, chosen from the top {N_PRODUCTS} merchandise products by sales, with any combination of countries and dates.",
                     "unsupported": "Multi-product selections: distinct invoices and AOV are not additive across products and invoice-level data is not published.",
                     "measures": {"sales_gbp": "sum of Quantity x UnitPrice (GBP), purchase lines only", "quantity": "sum of units",
                                  "invoices": "distinct InvoiceNo in the selection (additive across days and countries because every invoice belongs to exactly one day and country)",
                                  "aov_gbp": "sales_gbp / distinct invoices of the same selection (not the average line amount)",
                                  "product_aov_gbp": "for a single product: that product's sales / distinct invoices containing it (product value per invoice, not the whole-basket order value)"},
                     "top_n_reason": f"Only the top {N_PRODUCTS} merchandise products by sales are exported at product level to keep the public file small (about 0.7 MB in total); together they account for {{share:.1f}}% of merchandise sales."}}
    obj["scope"]["top_n_reason"] = obj["scope"]["top_n_reason"].format(share=100 * sum(p["sales_gbp"] for p in products) / totals["merch_sales_gbp"])
    obj["scope"]["top_n_share_pct"] = 100 * sum(p["sales_gbp"] for p in products) / totals["merch_sales_gbp"]
    return obj, desc, purchases


def build_segments(cfg):
    rfm = pd.read_csv(ROOT / cfg["paths"]["processed_dir"] / "customer_segments.csv")
    Z, _, _ = cf.transform_rfm(rfm)
    labels = rfm.cluster.to_numpy()
    comp, var, load = cl.pca_extension(Z, labels, cfg["seed"])
    rng = np.random.default_rng(cfg["seed"])
    idx = rng.choice(len(rfm), size=PCA_SAMPLE, replace=False)          # random order, no IDs published
    pts = [[round(float(comp[i, 0]), 3), round(float(comp[i, 1]), 3), int(labels[i])] for i in idx]
    R = J("all_results")
    prof = pd.read_csv(OUT / "tables" / "cluster_profile.csv")
    sweep = pd.read_csv(OUT / "tables" / "kmeans_sweep.csv")
    k = R["kmeans"]["k"]
    s2 = float(sweep.loc[sweep.k == 2, "silhouette"].iloc[0]); sk = float(sweep.loc[sweep.k == k, "silhouette"].iloc[0])
    best = int(sweep.loc[sweep.silhouette.idxmax(), "k"])
    from .clustering import k_profiles
    prof, labs = k_profiles(rfm, Z, sorted({best, k}), R["kmeans"]["n_init"], R["kmeans"]["random_state"])
    comparison = {str(kk): clean(v.to_dict("records")) for kk, v in prof.items()}
    c2, ck = comparison[str(best)], comparison[str(k)]
    ct = pd.crosstab(labs[best], labs[k])
    top_k = int(rfm.assign(_l=labs[k]).groupby("_l").Monetary.sum().idxmax())
    top_inside = int(ct[top_k].max()); top_size = int(ct[top_k].sum())
    return {
        "k_comparison": comparison,
        "definitions": {"Recency": "days from the customer's last purchase date to the reference date",
                        "Frequency": "number of DISTINCT invoices (not invoice lines)", "Monetary": "sum of positive LineAmount (GBP)",
                        "reference_date": R["rfm"]["reference_date"], "scope": R["rfm"]["scope"], "customers": R["rfm"]["customers"]},
        "k_sweep": table("kmeans_sweep"), "k_selected": k, "k_best_silhouette": best,
        "selection": {"rule": "Among k >= 3 with every cluster at least 3% of customers, choose the highest silhouette (rule fixed before profiling).",
                      "silhouette_k2": s2, "silhouette_selected": sk, "selected_k_maximises_silhouette_overall": bool(best == k),
                      "honest_note": (f"k={best} has the highest silhouette of all tested k ({s2:.3f} vs {sk:.3f} for k={k}). k={k} was chosen for practical use, not for silhouette: "
                                        f"k={best} only separates {c2[0]['customers']:,} frequent, higher-spending customers ({c2[0]['sales_share_pct']:.0f}% of sales) from {c2[1]['customers']:,} infrequent ones. "
                                        f"k={k} isolates {ck[0]['customers']:,} top-value customers ({ck[0]['sales_share_pct']:.0f}% of sales, median {ck[0]['frequency_median']:.0f} invoices; {top_inside:,} of {top_size:,} come from the k={best} frequent group) "
                                        f"from a mid-value group and a lapsed group, which supports different retention actions. "
                                        f"The silhouette of k={k} ({sk:.3f}) is also close to k=4 ({float(sweep.loc[sweep.k == 4, 'silhouette'].iloc[0]):.3f}). This is a judgement, stated before profiling as the rule below, not a silhouette optimum.")},
        "profiles": table("cluster_profile"), "pca_variance": table("pca_explained_variance"), "pca_loadings": table("pca_loadings"),
        "pca_sample": {"columns": ["pc1", "pc2", "cluster"], "rows": pts, "n_sample": PCA_SAMPLE, "n_total": int(len(rfm)),
                       "method": f"random sample (seed {cfg['seed']}) of {PCA_SAMPLE} of {len(rfm)} customers, shuffled; coordinates only, no identifiers or RFM values"},
        "skewness": table("rfm_skewness"), "sensitivity": {k_: R["kmeans"][k_] for k_ in ("sensitivity_ari_without_top1pct_monetary", "sensitivity_customers_removed", "raw_scale_min_cluster_size", "raw_scale_ari_vs_final")},
        "distance_demo": [{kk: (vv if not kk.startswith("customer_") else None) for kk, vv in r.items() if not kk.startswith("customer_")} for r in table("distance_demo")],
        "notes": ["PCA is for visualisation only and does not validate the clusters.", "Segment names were assigned after inspecting profiles; they are descriptive labels, not ground truth.",
                  "K-means uses standardised log1p(RFM); original-scale RFM is used for interpretation.", f"n_init={R['kmeans']['n_init']}, random_state={R['kmeans']['random_state']}, silhouette on all customers."],
    }


def rule_tables(prefix, suffix):
    df = pd.read_csv(OUT / "tables" / f"{prefix}_rules_{suffix}.csv")
    out = []
    for order in sorted(df.order.unique()):
        sub = df[df["order"] == order]
        row = {"order": int(order), "rule": sub.iloc[0]["rule"], "n_conditions": int(sub.iloc[0]["n_conditions"]), "predicted_class": int(sub.iloc[0]["predicted_class"])}
        for ds in sub.dataset:
            r = sub[sub.dataset == ds].iloc[0]
            row[ds] = {"raw_coverage": int(r.raw_coverage), "effective_coverage": int(r.effective_coverage),
                       "raw_precision": None if pd.isna(r.raw_precision) else float(r.raw_precision),
                       "effective_precision": None if pd.isna(r.effective_precision) else float(r.effective_precision)}
        out.append(row)
    return out


def build_classification(cfg):
    C = J("classification")
    cmp_ = pd.read_csv(OUT / "tables" / "model_comparison.csv")
    models = []
    for r in cmp_.to_dict("records"):
        v = str(r["variant"])
        kind = ("baseline" if r["model"] == "Majority baseline" else "simplified" if "simplified" in v else "sensitivity" if "sensitivity" in v else "selected")
        v_clean = {"original": "original training data", "oversampled": "training-only random oversampling"}.get(v.split("  ")[0], v.split("  ")[0])
        models.append({"model": r["model"], "variant": v_clean, "kind": kind, "split": r["split"], **{k: (None if pd.isna(r[k]) else r[k]) for k in
                       ["n", "accuracy", "macro_f1", "balanced_accuracy", "precision_pos", "recall_pos", "f1_pos", "tn", "fp", "fn", "tp", "n_rules", "total_conditions", "mean_rule_length"] if k in r}})
    info = C["dataset_info"]; cb = C["class_balance"]
    splits = table("class_distribution_by_split")
    # consistency: class counts across files
    ds = pd.read_csv(ROOT / cfg["paths"]["processed_dir"] / "classification_dataset.csv")
    assert int(ds.repeat_60d.sum()) == cb["class1_count"] and int((1 - ds.repeat_60d).sum()) == cb["class0_count"]
    for s in splits:
        sub = ds[ds.split == s["split"]]
        assert int(sub.repeat_60d.sum()) == s["class1_purchase"] and len(sub) == s["customers"]
    simp = pd.read_csv(OUT / "tables" / "rule_simplification_log.csv")
    sp = C["selected_params"]
    return {
        "target": {"question": "Will an existing customer make at least one positive purchase during the next 60 days?",
                   "positive_class": 1, "class_labels": {"0": "No purchase in outcome window", "1": "Purchase in outcome window"},
                   "class_order": [0, 1], "cutoff": "2011-08-31 (end of day; observation window = InvoiceDate < 2011-09-01 00:00)",
                   "outcome_window": "2011-09-01 to 2011-10-30 inclusive = half-open [2011-09-01, 2011-10-31), 60 days",
                   "data_ends": info["dataset_max_timestamp"], "eligible": info["eligible_customers"],
                   "not_eligible_new_customers": info["customers_active_in_outcome_not_eligible"],
                   "features": ["recency_days", "frequency_invoices", "monetary_gbp", "avg_order_value_gbp", "tenure_days", "n_distinct_products", "invoices_last_90d", "is_uk"],
                   "never_used": ["CustomerID", "future purchase counts or spending", "full-period features", "full-period cluster labels"]},
        "class_balance": cb, "splits": splits, "imbalance": C["imbalance"], "oversampling": C["oversampling"], "variant_selection": C["variant_selection"],
        "models": models, "significance": C["significance"],
        "selected_params": sp,
        "c45": {"label": "C4.5-style (custom implementation, not sklearn CART, not original C4.5)", "tree": (OUT / "rules" / "c45_tree.txt").read_text(),
                "leaves": C["c45_tree"]["leaves"], "depth": C["c45_tree"]["depth"], "root": C["root_split_example"],
                "rules": rule_tables("c45", "original"), "rules_simplified": rule_tables("c45", "simplified"),
                "settings": sp["c45_original"],
                "deviations": ["Validation reduced-error pruning instead of Quinlan's pessimistic pruning", "Numeric/binary attributes only (no multiway nominal splits)",
                               "No fractional-instance missing-value handling (no missing values occur; train medians impute)", "No C4.5rules MDL rule-set selection; root-to-leaf rules exported as-is",
                               "Thresholds are shortened midpoints between adjacent distinct values, not the largest training value below the midpoint",
                               "Includes: entropy, information gain, split information, gain ratio, average-gain filter, release-8 numeric threshold penalty, minimum leaf size, depth limit"]},
        "cn2": {"label": "Orange CN2 (Orange.classification.rules.CN2Learner, ordered rules)", "settings": sp["cn2_original"], "bin_edges": C["bin_edges"],
                "rules": rule_tables("cn2", "original"), "rules_simplified": rule_tables("cn2", "simplified"),
                "preprocessing": ["Numeric features discretised into 4 equal-frequency bins; edges learned on the ORIGINAL training split only", "Orange default preprocessors (remove all-NaN columns, require class, impute) are no-ops: there are no missing values",
                                  "restrict_equality=True: only 'feature = bin' selectors (no '!=')", "Quality measure: Laplace accuracy (Orange default is entropy)", "Exclusive ordered covering; first matching rule wins; explicit default rule"]},
        "simplification": {"criterion": "Remove one condition if whole-list validation macro-F1 drops by at most 0.005 and the rule's training Laplace precision falls by at most 0.03. Fixed before any test evaluation; rule order never changed.",
                           "log": clean(simp.astype(object).where(simp.notna(), None).to_dict("records")), "summary": C["simplified_summary"]},
        "bin_edges": C["bin_edges"],
        "safeguards": ["Features use only purchases before 2011-09-01 00:00", "Label uses only the 60-day outcome window; boundaries unit-tested (23:59 vs 00:00)", "CustomerID is never a predictor",
                       "Stratified 60/20/20 split by customer; zero overlap verified", "Medians and bin edges learned on training data only", "Validation used for tuning, pruning, simplification and variant choice; test used once after locking",
                       "Oversampling touches the training split only"],
        "limitations": ["Held-out-customer evaluation at one fixed historical cutoff; not evidence for other periods or deployment", f"Test set has {C['test_n']} customers; intervals are wide",
                        "Validation reused for tuning/pruning, so validation scores are optimistic", "Uncertainty from the fixed test set does not capture variation from retraining or from different historical cutoffs (bootstrap resamples test customers only; models are not refitted)", "Some tree leaves contain fewer than ten customers"],
    }


def build_basket(cfg, desc, purchases):
    from .association import build_baskets, direct_counts
    R = J("all_results"); AS = R["association"]
    d = dict(zip(desc.StockCode, desc.Description))
    rules = pd.read_csv(OUT / "tables" / "association_all_rules.csv", dtype={"antecedents": str, "consequents": str})
    M, _inv, items, _bstats = build_baskets(purchases)
    N = int(M.shape[0]); assert N == AS["eligible_baskets"]
    idx = {str(c): i for i, c in enumerate(items)}
    out = []
    for r in rules.itertuples():
        A, Cc = r.antecedents.split("|"), r.consequents.split("|")
        n_ac, n_a, n_c = direct_counts(M, idx, A + Cc), direct_counts(M, idx, A), direct_counts(M, idx, Cc)
        # exact counts must reproduce the mined metrics
        assert abs(n_ac / N - r.support) < 1e-9 and abs(n_ac / n_a - r.confidence) < 1e-9 and abs((n_ac / n_a) / (n_c / N) - r.lift) < 1e-6
        out.append({"a": [{"code": c, "name": d.get(c, "")} for c in A], "c": [{"code": c, "name": d.get(c, "")} for c in Cc],
                    "support": round(float(r.support), 6), "confidence": round(float(r.confidence), 6), "lift": round(float(r.lift), 4),
                    "baskets": n_ac, "n_antecedent": n_a, "n_consequent": n_c, "len": len(A) + len(Cc)})
    out.sort(key=lambda x: -x["lift"])
    top = table("association_top_rules")
    verified = table("association_manual_verification")
    interp = []
    for t in top[:5]:
        interp.append({"rule": f"{t['antecedent']} => {t['consequent']}", "text": f"{t['confidence']*100:.0f}% of baskets containing the antecedent also contain the consequent (lift {t['lift']:.1f}; {t['supporting_baskets']:,} supporting baskets, support {t['support']*100:.1f}%)."})
    return {"definition": {"basket": "one invoice of the positive purchase view (not cancelled, Quantity>0, UnitPrice>0)", "items": "StockCode (descriptions are display labels only)",
                           "merchandise_only": "non-merchandise codes (POST, DOT, M, AMAZONFEE, BANK CHARGES, gift vouchers ...) are excluded from baskets",
                           "binary_presence": "repeated lines of a product within an invoice count once", "denominator": f"{N:,} eligible baskets; the {AS['single_item_baskets']:,} single-item baskets stay in the denominator",
                           "countries": AS["countries_included"], "customer_id_required": False},
            "stats": {k: AS[k] for k in ["eligible_baskets", "invoices_in_positive_view", "invoices_dropped_no_merchandise", "distinct_products", "single_item_baskets", "repeated_lines_collapsed", "basket_stats"]},
            "thresholds": {"min_support": AS["min_support"], "min_support_baskets": AS["min_support_baskets"], "min_confidence": AS["min_confidence"], "max_itemset_length": AS["max_len"],
                           "algorithm": "FP-Growth (mlxtend) on a sparse boolean invoice x product matrix"},
            "counts": {"frequent_itemsets": AS["frequent_itemsets"], "itemsets_by_length": AS["itemsets_by_length"], "rules": AS["rules"]},
            "threshold_counts": table("association_threshold_counts"), "basket_sizes": table("basket_size_distribution"),
            "formulas": {"support": "n(A and C) / N", "confidence": "n(A and C) / n(A)", "lift": "confidence / (n(C) / N)"},
            "rules": out, "top_ranked": top, "manual_verification": [{k: v for k, v in x.items()} for x in verified], "interpretations": interp,
            "caveats": ["Filtering the exported rules does NOT rerun mining: itemsets below the mining support (1%) or rules below the mining confidence (50%) do not exist in this export.",
                        "Association is not causation; lift > 1 only means the products co-occur more than expected.", "Patterns come from one retailer with many wholesale buyers who purchase full sets."]}


REQUIREMENTS = [
    ("Data understanding and preprocessing (15%)", "Quality audit, three analysis views, simple random sampling, equal-frequency discretisation, Min-Max and Z-score", "src/data_loading.py, src/preprocessing.py", "Data Quality"),
    ("OLAP cube (20%)", "Star schema; Time x Country x Product; slice, dice, roll-up, drill-down; findings", "src/olap.py", "OLAP Explorer"),
    ("Similarity and clustering (15%)", "RFM, Euclidean and Manhattan distances, K-means k=2..8, PCA extension", "src/customer_features.py, src/clustering.py", "Customer Segments"),
    ("C4.5 + CN2 + rule optimisation (30%)", "Leakage-safe 60-day target, C4.5-style tree, Orange CN2, evaluation, rule simplification", "src/classification_dataset.py, src/c45.py, src/cn2_model.py, src/experiment.py, src/rule_simplification.py", "Classification"),
    ("Association analysis + imbalance (10%)", "Invoice baskets, FP-Growth, support/confidence/lift; imbalance criterion and sensitivity check", "src/association.py, src/experiment.py", "Market Basket / Classification"),
    ("Integration, report, presentation (10%)", "Technical report, presentation, notebook, dashboard", "report/, presentation/, notebooks/, frontend/", "Methodology"),
]
REFERENCES = [
    ("Dataset", "Chen, D. (2015). Online Retail [Dataset]. UCI Machine Learning Repository.", "https://doi.org/10.24432/C5BW33"),
    ("RFM case study", "Chen, D., Sain, S. L., & Guo, K. (2012). Journal of Database Marketing & Customer Strategy Management, 19(3), 197-208.", ""),
    ("C4.5", "Quinlan, J. R. (1993). C4.5: Programs for Machine Learning. Morgan Kaufmann.", ""),
    ("C4.5 numeric attributes", "Quinlan, J. R. (1996). Improved use of continuous attributes in C4.5. JAIR, 4, 77-90.", ""),
    ("CN2", "Clark, P., & Niblett, T. (1989). The CN2 induction algorithm. Machine Learning, 3(4), 261-283.", ""),
    ("CN2 improvements", "Clark, P., & Boswell, R. (1991). Rule induction with CN2: Some recent improvements. EWSL-91, 151-163.", ""),
    ("Orange", "Demsar, J., et al. (2013). Orange: Data mining toolbox in Python. JMLR, 14, 2349-2353.", ""),
    ("Association rules", "Agrawal, R., Imielinski, T., & Swami, A. (1993). Mining association rules between sets of items in large databases. ACM SIGMOD, 207-216.", ""),
    ("FP-Growth", "Han, J., Pei, J., & Yin, Y. (2000). Mining frequent patterns without candidate generation. ACM SIGMOD, 1-12.", ""),
    ("MLxtend", "Raschka, S. (2018). MLxtend. Journal of Open Source Software, 3(24), 638.", ""),
    ("scikit-learn", "Pedregosa, F., et al. (2011). Scikit-learn: Machine learning in Python. JMLR, 12, 2825-2830.", ""),
    ("Silhouette", "Rousseeuw, P. J. (1987). Silhouettes. Journal of Computational and Applied Mathematics, 20, 53-65.", ""),
    ("K-means", "Lloyd, S. P. (1982). Least squares quantization in PCM. IEEE Transactions on Information Theory, 28(2), 129-137.", ""),
    ("Data warehousing", "Kimball, R., & Ross, M. (2013). The Data Warehouse Toolkit (3rd ed.). Wiley.", ""),
    ("Textbook", "Han, J., Kamber, M., & Pei, J. (2012). Data Mining: Concepts and Techniques (3rd ed.). Morgan Kaufmann.", ""),
]


def scan_document(path: Path) -> dict:
    """Look for personal information / placeholders in a document before publishing it."""
    import zipfile
    txt = ""
    if path.suffix == ".pdf":
        import pypdf
        r = pypdf.PdfReader(str(path)); txt = " ".join(p.extract_text() or "" for p in r.pages)
        meta = " ".join(str(v) for v in (r.metadata or {}).values())
    else:
        with zipfile.ZipFile(path) as z:
            txt = " ".join(re.sub(r"<[^>]+>", " ", z.read(n).decode("utf8", "ignore")) for n in z.namelist() if n.startswith("ppt/slides/slide") or n.startswith("ppt/notesSlides/notesSlide"))
            meta = z.read("docProps/core.xml").decode("utf8", "ignore")
    import unicodedata
    txt = unicodedata.normalize("NFKC", txt)      # PDF ligatures (fi, fl) otherwise hide words
    issues = []
    if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", txt + meta): issues.append("email address found")
    if "/Users/" in txt + meta: issues.append("local file path found")
    if re.search(r"fkishtah|fariskishtah", txt + meta, re.I): issues.append("account name found")
    placeholder = bool(re.search(r"to be filled|\[TBD\]|lorem ipsum", txt, re.I))
    return {"personal_info_issues": issues, "placeholder_found": placeholder}


def build_downloads():
    DOWN.mkdir(parents=True, exist_ok=True)
    items = []
    for src, name, label in ((ROOT / "report" / "EED466_Technical_Report.pdf", "EED466_Technical_Report.pdf", "Technical report (PDF)"),
                             (ROOT / "presentation" / "EED466_Presentation.pptx", "EED466_Presentation.pptx", "Presentation (PPTX)")):
        if not src.exists():
            items.append({"label": label, "file": None, "status": "unavailable", "note": "File not found at export time."}); continue
        scan = scan_document(src)
        if scan["personal_info_issues"]:
            items.append({"label": label, "file": None, "status": "withheld", "note": "Not copied: " + ", ".join(scan["personal_info_issues"])}); continue
        shutil.copy2(src, DOWN / name)
        items.append({"label": label, "file": f"downloads/{name}", "size_bytes": src.stat().st_size, "sha256": sha(src),
                      "status": "draft" if scan["placeholder_found"] else "final",
                      "note": "Draft: the cover page still contains a placeholder for group member names." if scan["placeholder_found"] else "No placeholders or personal information detected."})
    return items


def assert_public_safe():
    """Fail the export if any published JSON contains customer-level keys or identifier-like fields."""
    bad_keys = re.compile(r'"(CustomerID|customer_id|InvoiceNo|invoice_no|customer_a|customer_b)"\s*:')
    for p in DATA.glob("*.json"):
        t = p.read_text()
        assert not bad_keys.search(t), f"{p.name}: identifier key present"
        assert not re.search(r'[:\[,]\s*-?(NaN|Infinity)\b', t), f"{p.name}: NaN/Infinity token"
        assert p.stat().st_size < 3_000_000, f"{p.name}: unexpectedly large"
    assert not list(FE.joinpath("public").rglob("*.xlsx")) and not list(FE.joinpath("public").rglob("*.pkl"))


def main():
    cfg = load_config()
    R, MAN = J("all_results"), json.loads((OUT / "run_manifest.json").read_text())
    if DATA.exists():
        for f in DATA.glob("*.json"): f.unlink()
    olap_obj, desc, purchases = build_olap(cfg)
    write("olap.json", olap_obj)
    write("segments.json", build_segments(cfg))
    clf = build_classification(cfg); write("classification.json", clf)
    write("basket.json", build_basket(cfg, desc, purchases))
    A, F, V = R["audit"], R["olap_findings"], R["views"]
    cl_p = pd.read_csv(OUT / "tables" / "cluster_profile.csv")
    cov = pd.DataFrame(olap_obj["month_coverage"]); monthly = pd.DataFrame(table("finding_monthly"))
    country = table("finding_by_country")
    top = cl_p.loc[cl_p.sales_share_pct.idxmax()]
    CB = clf["class_balance"]; SG = clf["significance"]
    kpis = [
        {"id": "sales", "label": "Positive purchase sales", "value": F["total_positive_sales_gbp"], "unit": "gbp", "definition": "Sum of Quantity x UnitPrice over view B (not cancelled, Quantity>0, UnitPrice>0). Not profit; includes postage/fee lines."},
        {"id": "invoices", "label": "Purchase invoices", "value": F["total_invoices"], "unit": "count", "definition": "Distinct InvoiceNo in view B."},
        {"id": "aov", "label": "Average order value", "value": F["overall_aov_gbp"], "unit": "gbp", "definition": "Positive purchase sales / distinct invoices (not the average line amount)."},
        {"id": "customers", "label": "Identified customers", "value": R["identified_customers"], "unit": "count", "definition": "Distinct CustomerID with at least one positive purchase."},
        {"id": "countries", "label": "Countries", "value": A["distinct_countries"], "unit": "count", "definition": "Distinct Country values in the raw file."},
        {"id": "uk_share", "label": "UK share of sales", "value": F["uk_share_pct"], "unit": "pct", "definition": "United Kingdom sales / total positive purchase sales."},
    ]
    findings = [
        {"title": "A UK-centred business", "text": f"The United Kingdom provides {F['uk_share_pct']:.1f}% of positive purchase sales and {F['uk_invoice_share_pct']:.1f}% of invoices."},
        {"title": "Autumn peak", "text": f"Among complete months, {pd.Timestamp(F['peak_complete_month']+'-01').strftime('%B %Y')} is the peak ({F['peak_over_median_ratio']:.2f}x the complete-month median); September-November 2011 contribute {F['sep_to_nov_2011_share_of_complete_months_pct']:.0f}% of complete-month sales. December 2011 covers only 9 of 31 days."},
        {"title": "Large export orders", "text": f"Non-UK invoices average £{F['non_uk_aov_gbp_pooled']:,.0f} versus £{F['uk_aov_gbp']:,.0f} in the UK; the Netherlands leads among countries with at least 30 invoices (£{F['top_non_uk_aov_gbp']:,.0f})."},
        {"title": "Concentrated customer value", "text": f"The '{top.segment_label}' segment is {top.customer_share_pct:.1f}% of customers but {top.sales_share_pct:.1f}% of identified-customer sales."},
        {"title": "Repeat purchase is predictable above baseline", "text": f"On held-out customers both rule models beat the majority baseline (test accuracy: baseline {SG['baseline']['accuracy']*100:.1f}%, C4.5-style {SG['c45']['accuracy']*100:.1f}%, CN2 {SG['cn2']['accuracy']*100:.1f}%); no statistically significant difference was detected between C4.5-style and CN2 on the held-out test set (McNemar p = {SG['c45_minus_cn2']['p_value_exact_mcnemar']:.2f})."},
        {"title": "Products come in families", "text": "Association rules are dominated by colour/design variants of the same product family, useful for bundling but not causal."},
    ]
    write("overview.json", {"kpis": kpis, "monthly": [{"month": r["Month"], "sales_gbp": r["sales_gbp"], "invoices": r["invoices"], "aov_gbp": r["aov_gbp"], "complete": r["complete_month"],
                                                      "days_covered": r["calendar_days_covered"], "days_in_month": r["days_in_month"]} for r in monthly.to_dict("records")],
                            "countries": [{"country": r["Country"], "sales_gbp": r["sales_gbp"], "share_pct": r["share_pct"], "invoices": r["invoices"], "aov_gbp": r["aov_gbp"]} for r in country[:12]],
                            "findings": findings,
                            "objective": "Understand sales patterns, identify customer segments, predict near-term repeat purchasing, and discover products commonly bought together.",
                            "scope": {"dataset": "UCI Online Retail (ID 352)", "period": f"{R['source']['date_min'][:10]} to {R['source']['date_max'][:10]}", "granularity": "invoice lines (not complete orders)",
                                      "historical": "Static historical analysis of 2010-2011 data; nothing on this site updates live."},
                            "limitations": ["Single UK retailer and one year; findings are historical and retailer-specific.", f"{A['missing_pct']['CustomerID']:.1f}% of lines have no CustomerID and are excluded from customer analyses.",
                                            "Purchase sales ignore returns; signed ledger totals are not reconciled accounting revenue; nothing here is profit.", "Wholesale outliers inflate monetary means and some product rankings.",
                                            "December 2011 is an incomplete month (9 of 31 days).", "Classification is evaluated at one fixed cutoff on held-out customers only."]})
    ledger = R["ledger_signed_total_gbp"]; canc = R["cancellation_total_gbp"]; npos = R["nonpositive_noncancel_total_gbp"]; purch = R["purchase_total_gbp"]
    recon = abs(ledger - (purch + canc + npos)) < 1.0
    write("quality.json", {"raw": {"rows": A["rows"], "columns": 8, "date_min": A["date_min"], "date_max": A["date_max"], "invoices": A["distinct_invoices"], "stock_codes": A["distinct_stockcodes"], "customers": A["distinct_customers"], "countries": A["distinct_countries"]},
                           "missing": table("missing_values"), "audit": {k: A[k] for k in ["exact_duplicate_rows", "cancellation_lines", "cancellation_invoices", "quantity_neg_zero_pos", "unitprice_neg_zero_pos", "negative_qty_not_cancellation", "repeated_invoice_stock_pairs_after_dedup", "rows_in_repeated_pairs_after_dedup", "stockcodes_with_multiple_descriptions", "stockcodes_with_multiple_descriptions_after_case_space_normalisation", "nonmerch_lines", "lines_per_invoice_median"]},
                           "duplicate_effect": R["duplicate_effect"], "flow": table("cleaning_audit"), "views": V,
                           "view_definitions": [{"id": "A", "name": "Audited ledger", "definition": "Raw rows minus exact duplicates; signed lines and cancellations retained and flagged.", "rows": V["ledger"]},
                                                {"id": "B", "name": "Positive purchase view", "definition": "Not cancelled (InvoiceNo not starting with C), Quantity > 0, UnitPrice > 0. Used for OLAP, baskets and repeat-purchase labels.", "rows": V["purchases"]},
                                                {"id": "C", "name": "Identified-customer purchase view", "definition": "View B with a known CustomerID. Used for RFM, clustering and classification.", "rows": V["identified"]}],
                           "totals": {"purchase_sales_gbp": purch, "ledger_signed_gbp": ledger, "cancellation_gbp": canc, "other_nonpositive_gbp": npos, "nonmerch_in_purchases_gbp": R["purchase_nonmerch_total_gbp"], "reconciles": bool(recon)},
                           "nonmerch": table("nonmerch_codes")[:14], "outliers": table("outlier_summary"),
                           "top_lines": [{k: r[k] for k in ("StockCode", "Description", "Quantity", "UnitPrice", "LineAmount", "Country")} for r in table("top_outlier_lines")],
                           "sample": table("sampling_comparison"), "discretisation": table("discretisation_monetary"), "normalisation": [{k: v for k, v in r.items() if k != "CustomerID"} for r in table("normalisation_demo")],
                           "notes": ["Rows are invoice lines, not complete orders.", "Purchase sales (view B) and the signed ledger total are different measures; neither is profit.",
                                     "Exact duplicates are removed under a stated, unprovable assumption; the effect is quantified above.", "Wholesale outliers are retained, not deleted."]})
    dls = build_downloads()
    exp_meta = {"exported_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "pipeline_run_utc": MAN["run_timestamp_utc"],
                "data_sha256": R["source"]["sha256"], "source_url": R["source"]["source_url"], "doi": R["source"]["doi"], "dataset_rows": R["source"]["rows"],
                "pipeline_checks_passed": MAN["verification"]["all_passed"], "pytest": MAN["verification"]["pytest"], "versions": {k: v for k, v in MAN["versions"].items() if k != "platform"},
                "seed": cfg["seed"], "export_files": sorted(["basket.json", "classification.json", "meta.json", "methodology.json", "olap.json", "overview.json", "quality.json", "segments.json"])}
    write("methodology.json", {"requirements": [dict(zip(["component", "work", "code", "page"], r)) for r in REQUIREMENTS], "references": [dict(zip(["topic", "citation", "url"], r)) for r in REFERENCES],
                               "commands": ["python3.11 -m venv .venv && source .venv/bin/activate", "pip install -r requirements-lock.txt", "python run_project.py --tests", "python -m src.build_report && python -m src.build_presentation && python -m src.build_docs", "python -m src.export_dashboard",
                                            "cd frontend && npm ci && npm run build"],
                               "provenance": {"dataset": "UCI Machine Learning Repository, Online Retail (ID 352), Chen (2015). DOI 10.24432/C5BW33. Original file used unchanged; not redistributed on this site.", "retail_context": "UK-based non-store online retailer; many wholesale customers.", "licence_note": "Cite the UCI dataset when reusing results."},
                               "libraries": [{"name": k, "version": v, "role": role} for k, v, role in [("pandas", MAN["versions"]["pandas"], "data handling and aggregation"), ("scikit-learn", MAN["versions"]["scikit-learn"], "K-means, StandardScaler, PCA, silhouette, stratified splits"),
                                                                                                        ("Orange3", MAN["versions"]["Orange3"], "CN2 rule induction"), ("mlxtend", MAN["versions"]["mlxtend"], "FP-Growth and association rules"), ("NumPy / SciPy", MAN["versions"]["numpy"] + " / " + MAN["versions"]["scipy"], "numerics, statistical tests")]],
                               "contributors": [{"name": "Nour El-Din", "note": "Credited as a contributor at the project owner's request. This is a credit only: it does not itemise tasks and is separate from repository access. The full group roster is not recorded and still needs confirmation."}],
                               "downloads": dls, "limitations": ["Single retailer and year", "Missing customer identities", "Purchase-only vs signed ledger", "Wholesale outliers", "Partial December 2011", "Fixed-cutoff classification", "C4.5-style and CN2 differ from the originals"],
                               "meta": exp_meta})
    write("meta.json", exp_meta)
    assert_public_safe()
    sizes = {p.name: p.stat().st_size for p in DATA.glob("*.json")}
    print("exported:", json.dumps(sizes)); print("downloads:", [(d["label"], d["status"]) for d in dls])


if __name__ == "__main__":
    main()
