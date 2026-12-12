"""Market-basket analysis: one invoice = one basket; FP-Growth (mlxtend) on a sparse boolean matrix."""
from __future__ import annotations
import numpy as np
import pandas as pd
import scipy.sparse as sp
from mlxtend.frequent_patterns import fpgrowth, association_rules


def build_baskets(purchases: pd.DataFrame):
    """Eligible baskets: positive, non-cancelled MERCHANDISE lines. Repeated product lines in an invoice
    collapse to one item (binary presence). Invoices left without merchandise are dropped (reported).
    Single-item invoices are KEPT in the denominator."""
    p = purchases
    merch = p[~p.IsNonMerch]
    pairs = merch[["InvoiceNo", "StockCode"]].drop_duplicates()
    inv_codes, inv_idx = np.unique(pairs.InvoiceNo.to_numpy(), return_inverse=True)
    items, it_idx = np.unique(pairs.StockCode.to_numpy(), return_inverse=True)
    M = sp.csr_matrix((np.ones(len(pairs), dtype=bool), (inv_idx, it_idx)), shape=(len(inv_codes), len(items)))
    stats = {
        "invoices_in_positive_view": int(p.InvoiceNo.nunique()),
        "eligible_baskets": int(len(inv_codes)),
        "invoices_dropped_no_merchandise": int(p.InvoiceNo.nunique() - len(inv_codes)),
        "distinct_products": int(len(items)),
        "lines_after_merch_filter": int(len(merch)), "item_incidences_after_collapse": int(len(pairs)),
        "repeated_lines_collapsed": int(len(merch) - len(pairs)),
        "single_item_baskets": int((np.asarray(M.sum(axis=1)).ravel() == 1).sum()),
        "countries_included": "all (no restriction)",
    }
    return M, inv_codes, items, stats


def basket_size_table(M) -> pd.DataFrame:
    s = np.asarray(M.sum(axis=1)).ravel()
    bins = [0, 1, 2, 5, 10, 20, 50, 10 ** 6]
    labels = ["1", "2", "3-5", "6-10", "11-20", "21-50", ">50"]
    c = pd.cut(pd.Series(s), bins=bins, labels=labels, right=True).value_counts().reindex(labels)
    t = pd.DataFrame({"basket_size": labels, "baskets": c.to_numpy()})
    t["share_pct"] = 100 * t.baskets / len(s)
    return t, {"mean": float(s.mean()), "median": float(np.median(s)), "max": int(s.max())}


def mine(M, items, min_support, min_conf, max_len):
    df = pd.DataFrame.sparse.from_spmatrix(M, columns=items)
    fi = fpgrowth(df, min_support=min_support, use_colnames=True, max_len=max_len)
    fi["length"] = fi.itemsets.apply(len)
    rules = association_rules(fi, metric="confidence", min_threshold=min_conf, num_itemsets=len(df))
    return fi, rules


def direct_counts(M, items_index: dict, itemset) -> int:
    """Number of baskets containing every item of the itemset, from the matrix (independent of mlxtend)."""
    cols = [items_index[i] for i in itemset]
    sub = M[:, cols]
    return int((np.asarray(sub.sum(axis=1)).ravel() == len(cols)).sum())


def rule_metrics_from_counts(n, n_a, n_c, n_ac) -> dict:
    """support = n_ac/n ; confidence = n_ac/n_a ; lift = confidence / (n_c/n)."""
    return {"support": n_ac / n, "confidence": n_ac / n_a, "lift": (n_ac / n_a) / (n_c / n)}


def select_rules(rules: pd.DataFrame, desc: dict, M, items, top_n: int, min_lift: float, n_baskets: int) -> pd.DataFrame:
    r = rules.copy()
    r = r[r.lift >= min_lift]
    r["ant"] = r.antecedents.apply(lambda s: tuple(sorted(s)))
    r["con"] = r.consequents.apply(lambda s: tuple(sorted(s)))
    # keep one direction of symmetric pairs (the higher-confidence one)
    r["pair"] = r.apply(lambda x: tuple(sorted(x.ant + x.con)), axis=1)
    r = r.sort_values(["confidence", "lift"], ascending=False).drop_duplicates("pair")
    # composite rank: mean of the ranks of support, confidence and lift (1 = best)
    r["score_rank"] = (r.support.rank(ascending=False) + r.confidence.rank(ascending=False) + r.lift.rank(ascending=False)) / 3
    r = r.sort_values(["score_rank", "lift"], ascending=[True, False]).head(top_n)
    idx = {c: i for i, c in enumerate(items)}
    r["supporting_baskets"] = r.apply(lambda x: direct_counts(M, idx, x.ant + x.con), axis=1)
    label = lambda t: " + ".join(f"{c} ({desc.get(c, '?')})" for c in t)
    out = pd.DataFrame({"antecedent": r.ant.apply(label), "consequent": r.con.apply(label), "support": r.support,
                        "confidence": r.confidence, "lift": r.lift, "supporting_baskets": r.supporting_baskets,
                        "antecedent_codes": r.ant.apply(lambda t: "|".join(t)), "consequent_codes": r.con.apply(lambda t: "|".join(t))})
    return out.reset_index(drop=True)
