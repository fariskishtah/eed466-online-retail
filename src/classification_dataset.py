"""Customer-level target and leakage-safe features at a fixed historical cutoff."""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from .preprocessing import equal_frequency_edges, assign_bins

FEATURES = ["recency_days", "frequency_invoices", "monetary_gbp", "avg_order_value_gbp",
            "tenure_days", "n_distinct_products", "invoices_last_90d", "is_uk"]
TARGET = "repeat_60d"


def build_dataset(identified: pd.DataFrame, cutoff: str, outcome_start: str, outcome_end_excl: str, recent_days: int,
                  data_max_ts: pd.Timestamp | None = None) -> tuple[pd.DataFrame, dict]:
    """One row per customer. Observation window: InvoiceDate < outcome_start (= end of day `cutoff`).
    Outcome window: outcome_start <= InvoiceDate < outcome_end_excl (half-open, 60 days).
    Features use ONLY observation-window rows; the label uses ONLY outcome-window rows."""
    cutoff_end = pd.Timestamp(cutoff) + pd.Timedelta(days=1)       # 2011-09-01 00:00 = end of 2011-08-31
    o0, o1 = pd.Timestamp(outcome_start), pd.Timestamp(outcome_end_excl)
    assert cutoff_end == o0, "outcome window must start immediately after the cutoff day"
    if data_max_ts is None:
        data_max_ts = identified.InvoiceDate.max()
    coverage_ok = bool(data_max_ts >= o1 - pd.Timedelta(minutes=1) or data_max_ts.normalize() >= (o1 - pd.Timedelta(days=1)))
    obs = identified[identified.InvoiceDate < o0]
    out = identified[(identified.InvoiceDate >= o0) & (identified.InvoiceDate < o1)]
    g = obs.groupby("CustomerID")
    last = g.InvoiceDate.max().dt.normalize()
    first = g.InvoiceDate.min().dt.normalize()
    freq = g.InvoiceNo.nunique()
    mon = g.LineAmount.sum()
    recent_mask = obs.InvoiceDate >= (o0 - pd.Timedelta(days=recent_days))
    rec_inv = obs[recent_mask].groupby("CustomerID").InvoiceNo.nunique().reindex(freq.index).fillna(0)
    country_last = obs.sort_values("InvoiceDate").groupby("CustomerID").Country.last()
    ds = pd.DataFrame({
        "CustomerID": freq.index.astype(int),
        "recency_days": (o0 - last).dt.days.to_numpy(),
        "frequency_invoices": freq.to_numpy(),
        "monetary_gbp": mon.to_numpy(),
        "avg_order_value_gbp": (mon / freq).to_numpy(),
        "tenure_days": (o0 - first).dt.days.to_numpy(),
        "n_distinct_products": g.StockCode.nunique().to_numpy(),
        "invoices_last_90d": rec_inv.to_numpy(),
        "is_uk": (country_last == "United Kingdom").astype(int).to_numpy(),
    })
    buyers = set(out.CustomerID.astype(int).unique())
    ds[TARGET] = ds.CustomerID.isin(buyers).astype(int)
    info = {"cutoff_end_of_day": str(cutoff_end - pd.Timedelta(seconds=1)), "observation_rows": int(len(obs)),
            "outcome_rows": int(len(out)), "outcome_window_days": int((o1 - o0).days),
            "dataset_max_timestamp": str(data_max_ts), "outcome_window_covered_by_data": coverage_ok,
            "eligible_customers": int(len(ds)), "customers_active_in_outcome_not_eligible": int(len(buyers - set(ds.CustomerID))),
            "obs_max_timestamp": str(obs.InvoiceDate.max()), "outcome_min_timestamp": str(out.InvoiceDate.min()),
            "outcome_max_timestamp": str(out.InvoiceDate.max())}
    return ds, info


def stratified_split(ds: pd.DataFrame, fractions: dict, seed: int):
    """60/20/20 stratified on the target; returns three DataFrames with zero customer overlap."""
    tr, rest = train_test_split(ds, test_size=fractions["val"] + fractions["test"], stratify=ds[TARGET], random_state=seed)
    va, te = train_test_split(rest, test_size=fractions["test"] / (fractions["val"] + fractions["test"]), stratify=rest[TARGET], random_state=seed)
    tr, va, te = (x.sort_values("CustomerID").reset_index(drop=True) for x in (tr, va, te))
    assert not (set(tr.CustomerID) & set(va.CustomerID) or set(tr.CustomerID) & set(te.CustomerID) or set(va.CustomerID) & set(te.CustomerID))
    return tr, va, te


class TrainPreprocessor:
    """Everything learned from TRAIN only: median imputation values, feature order, quantile bin edges
    (for CN2). Trees need no scaling, so no scaler is used for the classifiers."""

    def __init__(self, features=FEATURES, n_bins=4):
        self.features, self.n_bins = list(features), n_bins

    def fit(self, train: pd.DataFrame):
        self.medians_ = train[self.features].median()
        self.edges_ = {}
        for f in self.features:
            e = equal_frequency_edges(train[f].fillna(self.medians_[f]), self.n_bins)
            self.edges_[f] = e if len(e) > 2 else np.array([e[0], e[-1]])
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        return df[self.features].astype(float).fillna(self.medians_)

    def bins(self, X: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame({f: assign_bins(X[f], self.edges_[f]).to_numpy() for f in self.features}, index=X.index)


def random_oversample(X: pd.DataFrame, y: np.ndarray, seed: int):
    """Duplicate minority rows (with replacement) until classes are balanced. TRAINING DATA ONLY."""
    rng = np.random.default_rng(seed)
    y = np.asarray(y)
    counts = np.bincount(y, minlength=2)
    minority = int(counts.argmin())
    need = int(counts.max() - counts.min())
    pool = np.flatnonzero(y == minority)
    extra = rng.choice(pool, size=need, replace=True)
    idx = np.concatenate([np.arange(len(y)), extra])
    return X.iloc[idx].reset_index(drop=True), y[idx], idx
