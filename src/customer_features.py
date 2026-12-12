"""Customer-level RFM and distance demonstrations."""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler


def build_rfm(identified: pd.DataFrame, ref_date: pd.Timestamp | None = None) -> tuple[pd.DataFrame, pd.Timestamp]:
    """RFM from identified positive purchases.
    Recency   = days from the customer's latest purchase date to the reference date
    Frequency = number of DISTINCT invoices (not invoice lines)
    Monetary  = sum of positive LineAmount (GBP)
    Reference date = day after the last included purchase date."""
    if ref_date is None:
        ref_date = identified.InvoiceDate.max().normalize() + pd.Timedelta(days=1)
    g = identified.groupby("CustomerID")
    rfm = pd.DataFrame({
        "Recency": (ref_date - g.InvoiceDate.max().dt.normalize()).dt.days,
        "Frequency": g.InvoiceNo.nunique(),
        "Monetary": g.LineAmount.sum(),
    }).reset_index()
    rfm["CustomerID"] = rfm.CustomerID.astype(int)
    return rfm, ref_date


def transform_rfm(rfm: pd.DataFrame):
    """log1p then StandardScaler. Returns (Z, scaler, X_log)."""
    cols = ["Recency", "Frequency", "Monetary"]
    X = np.log1p(rfm[cols].to_numpy(float))
    sc = StandardScaler().fit(X)
    return sc.transform(X), sc, X


def skew_table(rfm: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for c in ["Recency", "Frequency", "Monetary"]:
        rows.append({"variable": c, "skew_raw": rfm[c].skew(), "skew_log1p": np.log1p(rfm[c]).skew(),
                     "median": rfm[c].median(), "mean": rfm[c].mean(), "max": rfm[c].max()})
    return pd.DataFrame(rows)


def distance_demo(rfm: pd.DataFrame, Z: np.ndarray, n: int) -> pd.DataFrame:
    """Euclidean and Manhattan distances between a few customers (raw vs standardised space).
    Only n*(n-1)/2 pairs are computed — no all-customer matrix."""
    idx = np.linspace(0, len(rfm) - 1, n).astype(int)
    order = np.argsort(rfm.Monetary.to_numpy())
    pick = order[idx]
    raw = rfm[["Recency", "Frequency", "Monetary"]].to_numpy(float)
    rows = []
    for a in range(n):
        for b in range(a + 1, n):
            i, j = pick[a], pick[b]
            rows.append({
                "customer_a": int(rfm.CustomerID[i]), "customer_b": int(rfm.CustomerID[j]),
                "euclid_raw": float(np.linalg.norm(raw[i] - raw[j])),
                "manhattan_raw": float(np.abs(raw[i] - raw[j]).sum()),
                "euclid_transformed": float(np.linalg.norm(Z[i] - Z[j])),
                "manhattan_transformed": float(np.abs(Z[i] - Z[j]).sum()),
                "monetary_share_of_raw_euclid_pct": float(100 * (raw[i][2] - raw[j][2]) ** 2 / max(np.sum((raw[i] - raw[j]) ** 2), 1e-12)),
            })
    return pd.DataFrame(rows)
