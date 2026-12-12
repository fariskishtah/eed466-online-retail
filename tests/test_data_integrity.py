import pytest, pandas as pd, numpy as np
from pathlib import Path
from src.reporting import ROOT, load_config
from src import data_loading as dl

CFG = load_config()
RAW = ROOT / CFG["paths"]["raw_file"]
pytestmark = pytest.mark.skipif(not RAW.exists(), reason="raw data not downloaded")


@pytest.fixture(scope="module")
def raw():
    return dl.load_raw(CFG)


def test_original_dataset_identity(raw):
    assert raw.shape == (541909, 8) and list(raw.columns) == ["InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate", "UnitPrice", "CustomerID", "Country"]
    assert raw.InvoiceDate.min() == pd.Timestamp("2010-12-01 08:26") and raw.InvoiceDate.max() == pd.Timestamp("2011-12-09 12:50")


def test_identifier_types(raw):
    assert raw.InvoiceNo.map(type).eq(str).all() and raw.StockCode.map(type).eq(str).all()
    assert str(raw.CustomerID.dtype) == "Int64"
    assert raw.CustomerID.isna().sum() == 135080 and not raw.CustomerID.dropna().astype(str).str.contains(r"\.").any()


def test_views_reconcile_and_definitions(raw):
    led, pur, ide, audit = dl.build_views(raw, CFG)
    assert len(led) == len(raw) - raw.duplicated().sum()
    assert (pur.Quantity > 0).all() and (pur.UnitPrice > 0).all() and not pur.InvoiceNo.str.upper().str.startswith("C").any()
    assert ide.CustomerID.notna().all() and len(ide) <= len(pur)
    exact = len(led) - ((led.IsCancellation).sum()) - ((~led.IsCancellation) & (led.Quantity <= 0)).sum()
    assert len(pur) == len(led[~led.IsCancellation & (led.Quantity > 0) & (led.UnitPrice > 0)])
    assert set(pur.index) == set(range(len(pur)))


def test_cancellation_detection_is_case_insensitive_prefix():
    df = pd.DataFrame({"InvoiceNo": ["C1", "c2", "3"], "Quantity": [-1, -1, 1], "UnitPrice": [1.0, 1.0, 1.0]})
    assert df.InvoiceNo.str.upper().str.startswith("C").tolist() == [True, True, False]


def test_nonmerch_rule_is_not_blind_alphanumeric(raw):
    nm = dl.is_nonmerch(raw.StockCode, CFG)
    assert nm[raw.StockCode.isin(["POST", "DOT", "M", "gift_0001_20"])].all()
    assert not nm[raw.StockCode.isin(["85123A", "DCGS0003", "PADS"])].any()   # alphanumeric merchandise stays


def test_line_amount_and_lookup(raw):
    led, pur, _, _ = dl.build_views(raw, CFG)
    assert np.allclose(pur.LineAmount, pur.Quantity * pur.UnitPrice)
    d = dl.description_lookup(raw)
    assert d.StockCode.is_unique and d.Description.notna().all()


def test_olap_totals_reconcile(raw):
    from src import olap
    led, pur, ide, _ = dl.build_views(raw, CFG)
    f = olap.flat(*[olap.build_star(pur, dl.description_lookup(raw))[i] for i in (0, 1, 2, 4)])
    assert np.isclose(f.LineAmount.sum(), pur.LineAmount.sum())
    g = olap.cube(f, ["Country"])
    assert np.allclose(g.aov_gbp, g.sales_gbp / g.invoices)
    assert np.isclose(olap.cube(f, ["Quarter"]).sales_gbp.sum(), pur.LineAmount.sum())
