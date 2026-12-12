import numpy as np, pandas as pd
from src.classification_dataset import build_dataset, stratified_split, TrainPreprocessor, FEATURES, TARGET

CFG = dict(cutoff="2011-08-31", outcome_start="2011-09-01", outcome_end_excl="2011-10-31", recent_days=90)


def tx(rows):
    df = pd.DataFrame(rows, columns=["CustomerID", "InvoiceNo", "InvoiceDate", "StockCode", "LineAmount", "Country"])
    df["InvoiceDate"] = pd.to_datetime(df.InvoiceDate)
    return df


BASE = [(1, "i1", "2011-06-01 10:00", "A", 50.0, "United Kingdom"), (2, "i2", "2011-08-31 23:59", "B", 20.0, "France")]


def test_future_rows_do_not_change_features():
    a = build_dataset(tx(BASE), **CFG, data_max_ts=pd.Timestamp("2011-12-09"))[0]
    future = BASE + [(1, "f1", "2011-09-15 10:00", "C", 9999.0, "United Kingdom"), (2, "f2", "2011-12-01 10:00", "D", 5000.0, "France")]
    b = build_dataset(tx(future), **CFG, data_max_ts=pd.Timestamp("2011-12-09"))[0]
    pd.testing.assert_frame_equal(a[["CustomerID"] + FEATURES], b[["CustomerID"] + FEATURES])


def test_window_boundaries_half_open():
    rows = BASE + [
        (3, "i3", "2011-06-01 10:00", "A", 10.0, "United Kingdom"), (3, "o3", "2011-08-31 23:59", "A", 10.0, "United Kingdom"),
        (4, "i4", "2011-06-01 10:00", "A", 10.0, "United Kingdom"), (4, "o4", "2011-10-31 00:00", "A", 10.0, "United Kingdom"),   # first instant AFTER window
        (5, "i5", "2011-06-01 10:00", "A", 10.0, "United Kingdom"), (5, "o5", "2011-10-30 23:59", "A", 10.0, "United Kingdom"),   # last minute inside
        (6, "i6", "2011-06-01 10:00", "A", 10.0, "United Kingdom"), (6, "o6", "2011-09-01 00:00", "A", 10.0, "United Kingdom"),   # first minute inside
    ]
    ds = build_dataset(tx(rows), **CFG, data_max_ts=pd.Timestamp("2011-12-09"))[0].set_index("CustomerID")
    assert ds.loc[3, TARGET] == 0       # purchase at 23:59 on the cutoff day is observation data, not outcome
    assert ds.loc[3, "frequency_invoices"] == 2
    assert ds.loc[4, TARGET] == 0 and ds.loc[5, TARGET] == 1 and ds.loc[6, TARGET] == 1
    assert ds.loc[6, "frequency_invoices"] == 1


def test_customers_without_history_are_not_eligible_and_one_row_per_customer():
    rows = BASE + [(9, "n1", "2011-09-20 10:00", "A", 10.0, "United Kingdom")]
    ds, info = build_dataset(tx(rows), **CFG, data_max_ts=pd.Timestamp("2011-12-09"))
    assert 9 not in set(ds.CustomerID) and ds.CustomerID.is_unique and info["customers_active_in_outcome_not_eligible"] == 1


def test_features_never_include_identifier_or_target():
    assert "CustomerID" not in FEATURES and TARGET not in FEATURES


def test_split_has_no_overlap_and_is_stratified():
    rng = np.random.default_rng(0)
    ds = pd.DataFrame({"CustomerID": np.arange(1000), TARGET: (rng.random(1000) < 0.3).astype(int)})
    tr, va, te = stratified_split(ds, {"train": .6, "val": .2, "test": .2}, 42)
    assert len(tr) + len(va) + len(te) == 1000 and abs(len(tr) - 600) <= 2
    assert not (set(tr.CustomerID) & set(va.CustomerID)) and not (set(tr.CustomerID) & set(te.CustomerID)) and not (set(va.CustomerID) & set(te.CustomerID))
    assert max(abs(d[TARGET].mean() - ds[TARGET].mean()) for d in (tr, va, te)) < 0.01


def test_preprocessor_uses_only_training_statistics():
    tr = pd.DataFrame({f: [1.0, 2.0, 3.0, 4.0] for f in FEATURES})
    te = pd.DataFrame({f: [1000.0, np.nan] for f in FEATURES})
    pp = TrainPreprocessor().fit(tr)
    out = pp.transform(te)
    assert (out.iloc[1] == 2.5).all()                  # NaN imputed with TRAIN median, not test statistics
    assert pp.edges_["recency_days"].max() == 4.0      # bin edges come from train only
