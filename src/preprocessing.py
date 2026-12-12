"""Required preprocessing demonstrations: sampling, discretisation, normalisation."""
from __future__ import annotations
import numpy as np
import pandas as pd


def simple_random_sample(df: pd.DataFrame, n: int, seed: int) -> pd.DataFrame:
    """Simple random sampling WITHOUT replacement (every row has equal inclusion probability)."""
    return df.sample(n=n, replace=False, random_state=seed)


def sample_vs_population(pop: pd.DataFrame, samp: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for col in ["Quantity", "UnitPrice", "LineAmount"]:
        rows.append({"statistic": f"mean {col}", "population": pop[col].mean(), "sample": samp[col].mean()})
        rows.append({"statistic": f"median {col}", "population": pop[col].median(), "sample": samp[col].median()})
    rows.append({"statistic": "share United Kingdom (%)", "population": 100 * (pop.Country == "United Kingdom").mean(),
                 "sample": 100 * (samp.Country == "United Kingdom").mean()})
    rows.append({"statistic": "share missing CustomerID (%)", "population": 100 * pop.CustomerID.isna().mean(),
                 "sample": 100 * samp.CustomerID.isna().mean()})
    out = pd.DataFrame(rows)
    out["relative_diff_pct"] = 100 * (out["sample"] - out["population"]) / out["population"]
    return out


def equal_frequency_edges(x: pd.Series, k: int) -> np.ndarray:
    """Equal-frequency (quantile) bin edges. Tied values can make several quantiles identical:
    duplicated edges are collapsed, so fewer than k bins may result (reported by the caller)."""
    # 'inverted_cdf' returns OBSERVED values as edges (no interpolated fractions) and matches the
    # right-closed bins (edge_i, edge_i+1] used by assign_bins.
    q = np.quantile(x.to_numpy(float), np.linspace(0, 1, k + 1), method="inverted_cdf")
    return np.unique(q)


def assign_bins(x: pd.Series, edges: np.ndarray) -> pd.Series:
    """Right-closed bins (edges[i], edges[i+1]]; the minimum falls in the first bin."""
    idx = np.searchsorted(edges[1:-1], x.to_numpy(float), side="left")
    return pd.Series(idx, index=x.index, name="bin")


def discretisation_demo(x: pd.Series, k: int) -> dict:
    ef = equal_frequency_edges(x, k)
    ef_bins = assign_bins(x, ef)
    ew = np.linspace(x.min(), x.max(), k + 1)
    ew_bins = assign_bins(x, ew)
    def tab(edges, bins, name):
        t = pd.DataFrame({"method": name, "bin": range(len(edges) - 1), "lower": edges[:-1], "upper": edges[1:]})
        t["count"] = bins.value_counts().reindex(range(len(edges) - 1), fill_value=0).to_numpy()
        t["share_pct"] = 100 * t["count"] / len(x)
        return t
    return {"edges_ef": ef, "edges_ew": ew, "table": pd.concat([tab(ef, ef_bins, "equal-frequency"), tab(ew, ew_bins, "equal-width")], ignore_index=True),
            "requested_bins": k, "equal_frequency_bins_obtained": len(ef) - 1}


def minmax(x: pd.Series, lo=None, hi=None) -> pd.Series:
    """x' = (x - min) / (max - min). lo/hi may be supplied (e.g. from TRAINING data)."""
    lo = x.min() if lo is None else lo
    hi = x.max() if hi is None else hi
    return (x - lo) / (hi - lo) if hi > lo else x * 0.0


def zscore(x: pd.Series, mu=None, sd=None) -> pd.Series:
    """z = (x - mean) / std (population std, ddof=0 as in sklearn StandardScaler)."""
    mu = x.mean() if mu is None else mu
    sd = x.std(ddof=0) if sd is None else sd
    return (x - mu) / sd if sd > 0 else x * 0.0


def normalisation_demo(rfm: pd.DataFrame, n: int) -> pd.DataFrame:
    cols = ["Recency", "Frequency", "Monetary"]
    demo = rfm.sort_values("Monetary").iloc[np.linspace(0, len(rfm) - 1, n).astype(int)][["CustomerID"] + cols].reset_index(drop=True)
    for c in cols:
        demo[f"{c}_minmax"] = minmax(demo[c], rfm[c].min(), rfm[c].max()).round(4)
        demo[f"{c}_z"] = zscore(demo[c], rfm[c].mean(), rfm[c].std(ddof=0)).round(3)
    return demo


TRANSFORMATION_MAP = pd.DataFrame([
    ("OLAP cube", "Raw GBP amounts and counts (no transform)", "Sums and averages must stay interpretable"),
    ("K-means / distances", "log1p(R,F,M) then z-score (StandardScaler)", "RFM is right-skewed; distance-based method needs comparable scales"),
    ("PCA", "Same log1p + z-score matrix as K-means", "PCA is scale sensitive; reuses the clustering representation"),
    ("C4.5 / CN2 classification", "Raw historical features; thresholds, medians and bins learned on TRAIN only", "Trees/rules are invariant to monotone scaling; fitting on train prevents leakage"),
    ("Association rules", "Binary invoice x product presence matrix", "Support/confidence/lift need item presence, not quantities"),
    ("Min-Max / Z-score demonstration", "Applied to raw R, F, M of identified customers (illustration only)", "Shows formulas; the K-means pipeline uses log1p + z-score"),
], columns=["analysis", "representation used", "reason"])
