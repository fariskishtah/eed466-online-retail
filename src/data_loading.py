"""Data acquisition, loading, quality audit and construction of the analysis views."""
from __future__ import annotations
import io, zipfile, urllib.request, datetime as dt
from pathlib import Path
import numpy as np
import pandas as pd
from .reporting import ROOT, sha256

DTYPES = {"InvoiceNo": str, "StockCode": str, "CustomerID": "Int64"}


def download_raw(cfg: dict) -> Path:
    """Download the original UCI Online Retail.xlsx (dataset 352) unless it exists locally."""
    target = ROOT / cfg["paths"]["raw_file"]
    if target.exists():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(cfg["data"]["url"], timeout=120) as r:
        blob = r.read()
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        name = cfg["data"]["xlsx_name_in_zip"]
        assert name in z.namelist(), f"unexpected archive content: {z.namelist()}"
        target.write_bytes(z.read(name))
    return target


def load_raw(cfg: dict) -> pd.DataFrame:
    """Read the workbook with identifiers as strings; cache a pickle (not shipped)."""
    raw = ROOT / cfg["paths"]["raw_file"]
    cache = ROOT / cfg["paths"]["cache_dir"] / "raw.pkl"
    if cache.exists() and cache.stat().st_mtime > raw.stat().st_mtime:
        # The cache is written only by this function on this machine (trusted, never shipped).
        return pd.read_pickle(cache)
    df = pd.read_excel(raw, dtype=DTYPES)
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    cache.parent.mkdir(parents=True, exist_ok=True)
    df.to_pickle(cache)
    return df


def is_nonmerch(stock: pd.Series, cfg: dict) -> pd.Series:
    codes = {c.upper() for c in cfg["data"]["nonmerch_codes"]}
    s = stock.str.strip().str.upper()
    m = s.isin(codes)
    for p in cfg["data"]["nonmerch_prefixes"]:
        m |= s.str.startswith(p.upper())
    return m


def source_info(cfg: dict, raw: pd.DataFrame) -> dict:
    p = ROOT / cfg["paths"]["raw_file"]
    return {
        "dataset": "UCI Online Retail (id 352)", "source_url": cfg["data"]["url"], "doi": cfg["data"]["doi"],
        "retrieval_or_file_date": dt.date.fromtimestamp(p.stat().st_mtime).isoformat(),
        "file": cfg["paths"]["raw_file"], "sha256": sha256(p), "size_bytes": p.stat().st_size,
        "rows": int(len(raw)), "columns": list(raw.columns), "advertised_rows": cfg["data"]["advertised_rows"],
        "rows_match_advertised": bool(len(raw) == cfg["data"]["advertised_rows"]),
        "date_min": str(raw.InvoiceDate.min()), "date_max": str(raw.InvoiceDate.max()),
    }


DATA_DICTIONARY = [
    ("InvoiceNo", "Nominal / identifier", "6-digit invoice number; prefix 'C' marks a cancellation. One invoice has many lines."),
    ("StockCode", "Nominal / identifier", "Product (item) code; a few codes are non-merchandise (postage, fees, adjustments)."),
    ("Description", "Text / nominal", "Product name as typed on the invoice line; can be missing or vary for one StockCode."),
    ("Quantity", "Numeric (integer)", "Units on the line; negative for cancellations/adjustments."),
    ("InvoiceDate", "Datetime", "Invoice date and time (minute resolution)."),
    ("UnitPrice", "Numeric (GBP)", "Price per unit in pounds sterling."),
    ("CustomerID", "Nominal / identifier (nullable)", "5-digit customer id; missing for many lines (guest/unidentified)."),
    ("Country", "Nominal", "Customer country; observed. No state/city is available."),
]


def quality_audit(raw: pd.DataFrame, cfg: dict) -> dict:
    """Compute all required data-quality counts on the RAW file (before any removal)."""
    a: dict = {}
    a["rows"] = len(raw)
    a["date_min"], a["date_max"] = str(raw.InvoiceDate.min()), str(raw.InvoiceDate.max())
    a["distinct_invoices"] = int(raw.InvoiceNo.nunique())
    a["distinct_stockcodes"] = int(raw.StockCode.nunique())
    a["distinct_customers"] = int(raw.CustomerID.nunique())
    a["distinct_countries"] = int(raw.Country.nunique())
    a["missing"] = {c: int(raw[c].isna().sum()) for c in raw.columns}
    a["missing_pct"] = {c: round(100 * raw[c].isna().mean(), 3) for c in raw.columns}
    a["exact_duplicate_rows"] = int(raw.duplicated().sum())
    canc = raw.InvoiceNo.str.upper().str.startswith("C")
    a["cancellation_lines"] = int(canc.sum())
    a["cancellation_invoices"] = int(raw.loc[canc, "InvoiceNo"].nunique())
    a["quantity_neg_zero_pos"] = [int((raw.Quantity < 0).sum()), int((raw.Quantity == 0).sum()), int((raw.Quantity > 0).sum())]
    a["unitprice_neg_zero_pos"] = [int((raw.UnitPrice < 0).sum()), int((raw.UnitPrice == 0).sum()), int((raw.UnitPrice > 0).sum())]
    a["negative_qty_not_cancellation"] = int(((raw.Quantity < 0) & ~canc).sum())
    a["cancellation_with_positive_qty"] = int((canc & (raw.Quantity > 0)).sum())
    a["invoice_numbers_not_matching_C?digits"] = sorted(raw.loc[~raw.InvoiceNo.str.match(r"^C?\d+$"), "InvoiceNo"].unique().tolist())[:10]
    dedup = raw.drop_duplicates()
    pair_counts = dedup.groupby(["InvoiceNo", "StockCode"]).size()
    a["repeated_invoice_stock_pairs_after_dedup"] = int((pair_counts > 1).sum())
    a["rows_in_repeated_pairs_after_dedup"] = int(pair_counts[pair_counts > 1].sum())
    d = raw.dropna(subset=["Description"]).copy()
    d["Description"] = d.Description.str.strip()
    a["stockcodes_with_multiple_descriptions"] = int((d.groupby("StockCode").Description.nunique() > 1).sum())
    dn = d.assign(D=d.Description.str.upper().str.replace(r"\s+", " ", regex=True))
    a["stockcodes_with_multiple_descriptions_after_case_space_normalisation"] = int((dn.groupby("StockCode").D.nunique() > 1).sum())
    a["description_missing_and_price_zero"] = int((raw.Description.isna() & (raw.UnitPrice == 0)).sum())
    a["nonmerch_lines"] = int(is_nonmerch(raw.StockCode, cfg).sum())
    a["lines_per_invoice_median"] = float(raw.groupby("InvoiceNo").size().median())
    a["note"] = "Rows are invoice LINES, not complete orders; an order/invoice has several lines."
    return a


def description_lookup(raw: pd.DataFrame) -> pd.DataFrame:
    """One display description per StockCode: the most frequent observed description (valid sales lines
    preferred); ties broken alphabetically. Codes without any observed description get 'UNKNOWN <code>'."""
    d = raw.dropna(subset=["Description"]).copy()
    d["Description"] = d.Description.str.strip().str.upper().str.replace(r"\s+", " ", regex=True)
    d = d[d.Description != ""]
    d["w"] = np.where((d.Quantity > 0) & (d.UnitPrice > 0), 1, 0)
    g = d.groupby(["StockCode", "Description"]).agg(w=("w", "sum"), n=("w", "size")).reset_index()
    g = g.sort_values(["StockCode", "w", "n", "Description"], ascending=[True, False, False, True])
    best = g.drop_duplicates("StockCode")[["StockCode", "Description"]]
    out = pd.DataFrame({"StockCode": raw.StockCode.unique()}).merge(best, how="left", on="StockCode")
    out["DescriptionSource"] = np.where(out.Description.isna(), "none_observed", "most_frequent_observed")
    out["Description"] = out.Description.fillna("UNKNOWN " + out.StockCode)
    return out.sort_values("StockCode").reset_index(drop=True)


def build_views(raw: pd.DataFrame, cfg: dict):
    """Return (ledger, purchases, identified, audit_table).

    ledger      A: raw minus exact duplicates (signed lines, cancellations retained and flagged)
    purchases   B: non-cancelled lines with Quantity>0 and UnitPrice>0
    identified  C: B with known CustomerID
    Exclusions are sequential; each removed row has exactly one (first-hit) reason.
    """
    df = raw.copy()
    df["LineAmount"] = df.Quantity * df.UnitPrice
    df["IsCancellation"] = df.InvoiceNo.str.upper().str.startswith("C")
    df["IsNonMerch"] = is_nonmerch(df.StockCode, cfg)
    steps = [("Raw file (invoice lines)", len(df), 0, "")]
    if cfg["data"]["drop_exact_duplicates"]:
        dup = df.duplicated()
        steps.append(("Remove exact duplicate rows", int((~dup).sum()), int(dup.sum()), "all 8 columns identical to an earlier row"))
        df = df[~dup]
    ledger = df.copy()
    steps.append(("A. Audited ledger", len(ledger), 0, "signed lines, cancellations kept"))
    r1 = ledger.IsCancellation
    steps.append(("Remove cancellation invoices (prefix C)", int((~r1).sum()), int(r1.sum()), "InvoiceNo starts with C (case-insensitive)"))
    rest = ledger[~r1]
    r2 = rest.Quantity <= 0
    steps.append(("Remove Quantity <= 0 (non-C)", int((~r2).sum()), int(r2.sum()), "stock write-offs / adjustments without a C invoice"))
    rest = rest[~r2]
    r3 = rest.UnitPrice <= 0
    steps.append(("Remove UnitPrice <= 0", int((~r3).sum()), int(r3.sum()), "free items, bad-debt adjustments"))
    purchases = rest[~r3].copy()
    steps.append(("B. Positive purchase view", len(purchases), 0, "Quantity>0, UnitPrice>0, not cancelled"))
    r4 = purchases.CustomerID.isna()
    steps.append(("Remove missing CustomerID", int((~r4).sum()), int(r4.sum()), "needed only for customer-level analyses"))
    identified = purchases[~r4].copy()
    steps.append(("C. Identified-customer purchase view", len(identified), 0, "B with known CustomerID"))
    audit = pd.DataFrame(steps, columns=["step", "rows_remaining_or_view_size", "rows_removed_at_step", "reason"])
    return ledger.reset_index(drop=True), purchases.reset_index(drop=True), identified.reset_index(drop=True), audit


def duplicate_effect(raw: pd.DataFrame) -> dict:
    dup = raw.duplicated(keep="first")
    pos = (raw.Quantity > 0) & (raw.UnitPrice > 0) & ~raw.InvoiceNo.str.upper().str.startswith("C")
    amt = raw.Quantity * raw.UnitPrice
    tot, rem = float(amt[pos].sum()), float(amt[pos & dup].sum())
    return {"duplicate_rows": int(dup.sum()), "duplicate_rows_in_positive_view": int((pos & dup).sum()),
            "positive_sales_before_dedup": tot, "positive_sales_in_duplicates": rem,
            "share_of_positive_sales_pct": 100 * rem / tot,
            "assumption": "Identical rows (same invoice, product, minute, quantity, price, customer) are treated as accidental repeats; this cannot be proven, so the effect is quantified."}


def nonmerch_evidence(raw: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Evidence table for stock codes that do not match the ordinary 5-digit(+letters) pattern."""
    odd = raw[~raw.StockCode.str.match(r"^\d{5}[A-Za-z]{0,2}$")].copy()
    odd["amt"] = odd.Quantity * odd.UnitPrice
    t = odd.groupby("StockCode").agg(lines=("amt", "size"), signed_amount=("amt", "sum"),
                                     description=("Description", lambda s: s.dropna().iloc[0] if s.notna().any() else ""))
    t["excluded_as_nonmerch"] = is_nonmerch(pd.Series(t.index, index=t.index), cfg)
    return t.sort_values("lines", ascending=False).reset_index()


def outlier_table(purchases: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for col in ["Quantity", "UnitPrice", "LineAmount"]:
        q = purchases[col].quantile([0.5, 0.99, 0.999])
        rows.append({"variable": col, "median": q[0.5], "p99": q[0.99], "p99.9": q[0.999],
                     "max": purchases[col].max(), "n_above_p99.9": int((purchases[col] > q[0.999]).sum())})
    return pd.DataFrame(rows)


def top_outlier_lines(purchases: pd.DataFrame, n=8) -> pd.DataFrame:
    cols = ["InvoiceNo", "StockCode", "Description", "Quantity", "UnitPrice", "LineAmount", "CustomerID", "Country"]
    return purchases.sort_values("LineAmount", ascending=False)[cols].head(n)
