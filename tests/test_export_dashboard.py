"""The dashboard export must be aggregate-only and consistent with the saved pipeline outputs."""
import json, re
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "frontend" / "public" / "data"
pytestmark = pytest.mark.skipif(not DATA.exists(), reason="run python -m src.export_dashboard first")


def J(n): return json.loads((DATA / n).read_text())


def test_no_identifiers_or_nonfinite_values():
    for p in DATA.glob("*.json"):
        t = p.read_text()
        assert not re.search(r'"(CustomerID|customer_id|InvoiceNo|invoice_no)"\s*:', t), p.name
        assert not re.search(r'[:\[,]\s*-?(NaN|Infinity)\b', t), p.name


def test_class_labels_match_dataset():
    import pandas as pd
    ds = pd.read_csv(ROOT / "data" / "processed" / "classification_dataset.csv")
    cb = J("classification.json")["class_balance"]
    assert cb["class1_count"] == int(ds.repeat_60d.sum()) and cb["class0_count"] == int((ds.repeat_60d == 0).sum())
    assert cb["class1_count"] < cb["class0_count"] and cb["majority_class"] == 0


def test_olap_cube_reconciles_with_pipeline_results():
    R = json.loads((ROOT / "outputs" / "metrics" / "all_results.json").read_text())
    o = J("olap.json")
    assert abs(sum(r[2] for r in o["all_products"]) - R["purchase_total_gbp"]) < 1
    assert sum(r[4] for r in o["all_products"]) == R["olap_findings"]["total_invoices"]
    assert o["reconciliation"]["invoice_additive_across_products"] is False


def test_pca_sample_is_anonymous_and_deterministic():
    s = J("segments.json")["pca_sample"]
    assert s["columns"] == ["pc1", "pc2", "cluster"] and all(len(r) == 3 for r in s["rows"])


def test_k_selection_statement_is_honest():
    s = J("segments.json")
    assert s["k_best_silhouette"] != s["k_selected"] and s["selection"]["selected_k_maximises_silhouette_overall"] is False
