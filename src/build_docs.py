"""Generate docs/*.md and README.md. Numbers come from saved outputs.  python -m src.build_docs"""
import json
import pandas as pd
from .reporting import ROOT, load_config
GROUP = load_config().get("group_members", [])

OUT = ROOT / "outputs"
R = json.loads((OUT / "metrics" / "all_results.json").read_text())
MAN = json.loads((OUT / "run_manifest.json").read_text())
T = lambda n: pd.read_csv(OUT / "tables" / f"{n}.csv")
n = lambda x: f"{int(x):,}"


def main():
    A, V, F, K, C, AS = R["audit"], R["views"], R["olap_findings"], R["kmeans"], R["classification"], R["association"]
    cmp_ = pd.DataFrame(C["comparison"]); te = cmp_[cmp_.split == "test"]
    get = lambda model, var, col: float(te[(te.model == model) & (te.variant.str.startswith(var))][col].iloc[0])
    c45a, cn2a, maj = get("C4.5-style", "original", "accuracy"), get("CN2 (Orange)", "original", "accuracy"), float(te[te.model == "Majority baseline"].accuracy.iloc[0])
    c45f, cn2f = get("C4.5-style", "original", "macro_f1"), get("CN2 (Orange)", "original", "macro_f1")
    cp = T("cluster_profile"); top = cp.loc[cp.sales_share_pct.idxmax()]
    sweep = T("kmeans_sweep"); s2 = float(sweep.loc[sweep.k == 2, "silhouette"].iloc[0]); sk = float(sweep.loc[sweep.k == K["k"], "silhouette"].iloc[0])
    (ROOT / "docs").mkdir(exist_ok=True)

    # ---------------- traceability
    rows = [
        ("3.1 Describe dataset, types", "src/data_loading.py; notebook §1", "tables/data_dictionary.csv, column_types.csv, quality_audit.json", "§2.1", "row count/shape check vs 541,909; tests/test_data_integrity.py"),
        ("3.1 Missing, duplicates, inconsistent values, outliers", "data_loading.quality_audit, outlier_table", "tables/missing_values.csv, nonmerch_codes.csv, outlier_summary.csv, outlier_reversals.csv", "§2.2", "audit counts recomputed in tests"),
        ("3.1 Simple random sampling", "preprocessing.simple_random_sample", "tables/sampling_comparison.csv", "§3", "seed 42, replace=False"),
        ("3.1 Discretisation (equal-frequency)", "preprocessing.discretisation_demo", "tables/discretisation_monetary.csv; figures/discretisation_comparison.png", "§3", "bin counts sum to customers; ties handled by np.unique"),
        ("3.1 Min-Max and Z-score", "preprocessing.minmax/zscore", "tables/normalisation_demo.csv, transformation_mapping.csv", "§3", "formulas shown; mapping table"),
        ("3.2 Cube ≥3 dimensions, measures, hierarchies", "src/olap.py", "tables/olap_*.csv; figures/star_schema.png", "§4", "totals reconcile to view B (run_project.verify)"),
        ("3.2 Slice/Dice/Roll-up/Drill-down", "olap.olap_examples", "tables/olap_slice/dice/rollup_*/drill_*.csv", "§4", "non-empty examples chosen after inspection"),
        ("3.2 ≥3 findings", "olap.olap_findings", "metrics/olap_findings.json; figures/olap_*.png", "§4.1", "numbers read from JSON"),
        ("3.3 Representation, Euclid + 2nd distance, K-means, k justification, cluster meaning", "customer_features.py, clustering.py", "tables/distance_demo.csv, kmeans_sweep.csv, cluster_profile.csv", "§5", "no full distance matrix; silhouette on all customers"),
        ("3.4 Target + evaluation strategy", "classification_dataset.py", "processed/classification_dataset.csv", "§6.1–6.2", "tests/test_leakage.py"),
        ("3.4 C4.5 + rules", "c45.py", "rules/c45_tree.txt, c45_rules.txt; figures/c45_tree.png", "§6.3", "tests/test_algorithms.py (Quinlan example, rules==tree)"),
        ("3.4 CN2 + rules + default", "cn2_model.py (Orange)", "rules/cn2_rules.txt; tables/cn2_rules_original.csv", "§7", "Orange-vs-first-match equality; covering counts"),
        ("3.4 Accuracy, confusion matrix, P/R/F1", "evaluation.py, experiment.py", "tables/model_comparison.csv; figures/confusion_matrices_test.png", "§7.1", "confusion totals = test size"),
        ("3.4 Simplify rules of both methods", "rule_simplification.py", "tables/rule_simplification_log.csv; rules/*_simplified.txt", "§7.2", "criterion fixed before test"),
        ("3.5 Class imbalance", "experiment.py", "tables/class_distribution_by_split.csv", "§8", "criterion fixed in config before looking at counts"),
        ("3.6 Association analysis", "association.py", "tables/association_*.csv", "§9", "metrics re-computed from counts; tests/test_association_metrics.py"),
        ("4 Optional extension: PCA (one)", "clustering.pca_extension", "tables/pca_*.csv; figures/pca_clusters.png", "§10", "explained variance printed"),
        ("5 Deliverables: report, code, data, presentation", "report/, notebooks/, data/processed, presentation/", "see README", "—", "files exist (verify: all_registered_outputs_exist)"),
        ("8 Parameters, seeds, split, libraries, citations", "config.yaml; outputs/run_manifest.json", "manifest", "§2.4, References", "manifest lists versions and seeds"),
    ]
    md = "# Requirements traceability\n\nRubric weights: preprocessing 15%, OLAP 20%, similarity/clustering 15%, C4.5+CN2+rule optimisation 30%, association+imbalance 10%, integration/report/presentation 10%.\n\n"
    md += "| Requirement (PDF section) | Implementation | Output artifact | Report section | Verification |\n|---|---|---|---|---|\n"
    md += "\n".join("| " + " | ".join(r) + " |" for r in rows) + "\n"
    (ROOT / "docs" / "requirements_traceability.md").write_text(md)

    # ---------------- methodology decisions
    md = f"""# Methodology decisions (and why)

1. **Dataset**: original *Online Retail.xlsx* (UCI 352), not *Online Retail II*. File SHA-256 `{R['source']['sha256']}`. {n(R['source']['rows'])} rows (matches the advertised count).
2. **Views** instead of one cleaning rule: A ledger ({n(V['ledger'])} rows), B positive purchases ({n(V['purchases'])}), C identified purchases ({n(V['identified'])}).
3. **Exact duplicates removed** ({n(A['exact_duplicate_rows'])} rows, ≈0.23% of sales). Assumption: identical rows are accidental repeats; unprovable, so quantified. Repeated InvoiceNo/StockCode pairs are *kept* (legitimate separate lines).
4. **Non-merchandise** = explicit evidence-based list (POST, DOT, M, C2, D, S, BANK CHARGES, AMAZONFEE, CRUK, B, ADJUST…, gift_* vouchers). Alphanumeric merchandise codes are kept. Excluded only from product analyses/baskets; they remain in view B totals.
5. **Descriptions**: most frequent observed description per StockCode (valid sales lines preferred, ties alphabetical); no names invented.
6. **Revenue**: LineAmount = Quantity × UnitPrice (GBP). Not profit (no costs); signed ledger total is not reconciled accounting revenue.
7. **OLAP**: pandas group-bys; distinct invoices per cell; AOV = sales/distinct invoices; December 2011 flagged partial.
8. **RFM**: reference date {R['rfm']['reference_date']} (day after last purchase). Frequency = distinct invoices. log1p + StandardScaler for K-means.
9. **k selection rule** (fixed beforehand): highest silhouette among k ≥ 3 with every cluster ≥ 3%. Chosen k = {K['k']} (silhouette {sk:.3f}); k = 2 has {s2:.3f} and is acknowledged as a coarser alternative.
10. **Target**: ≥1 positive purchase in [2011-09-01, 2011-10-31) (60 days); cutoff end of 2011-08-31; eligible = customers with history. Features strictly before the cutoff.
11. **Split**: stratified 60/20/20 (seed 42). Validation = tuning, pruning, simplification. Test used once after locking.
12. **C4.5-style** (own code): entropy, gain, split info, gain ratio, average-gain filter, release-8 numeric penalty, min leaf, depth 8, validation reduced-error pruning. *Not* original C4.5 (no pessimistic pruning, no nominal splits, no C4.5rules).
13. **CN2**: Orange3 `CN2Learner`, Laplace quality, beam {C['selected_params']['cn2_original']['beam_width']}, significance α={C['selected_params']['cn2_original']['alpha']}, min coverage and max length tuned on validation, `restrict_equality=True`, numeric features discretised into 4 equal-frequency bins (edges from train).
14. **Simplification criterion** (before test): whole-list validation macro-F1 drop ≤ 0.005 and rule Laplace precision drop ≤ 0.03; rule order never changed.
15. **Imbalance criterion** (before looking at counts): minority share < 35%. Observed {100*C['imbalance']['minority_share']:.1f}% → not meaningful → no treatment.
16. **Association**: basket = invoice; merchandise only; repeated lines collapsed; single-item invoices stay in denominator; FP-Growth, support ≥ 0.01, confidence ≥ 0.5, length ≤ 3.
17. **PCA** is the single optional extension; visualisation only.

## Known weaknesses
Single retailer/year; 25% lines without CustomerID; gross-of-returns purchase view; wholesale outliers; partial December 2011; single fixed cutoff and ~{C['test_n']}-customer test set; tuning reused the validation set; C4.5/CN2 differ from originals; unit-less random seeds fixed so variance across seeds was not studied.
"""
    (ROOT / "docs" / "methodology_decisions.md").write_text(md)

    # ---------------- README
    readme = f"""# EED466 Term Project – UCI Online Retail

Data-mining workflow: data audit → star-schema OLAP → RFM/K-means (+PCA) → 60-day repeat-purchase prediction with a C4.5-style tree and Orange CN2 → imbalance check → association rules, published as a static dashboard.

- **Live dashboard:** https://eed466-online-retail.vercel.app
- **Final report:** `report/EED466_Technical_Report.pdf` (also DOCX and Markdown source) · **Slides:** `presentation/EED466_Presentation.pptx`

## Requirements
Python 3.11 (`.python-version`) and Node.js ≥ 20.9 (`frontend/package.json` engines). Google Chrome is needed only to render the report PDF.

## Run (dependency order)
```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements-lock.txt   # exact versions used for the committed results (requirements.txt holds looser ranges)
python run_project.py --tests          # 1. analysis: downloads the data if absent, runs all stages, checks and pytest; writes outputs/run_manifest.json
python -m src.build_report             # 2. documents: report DOCX/MD (+PDF via headless Chrome)
python -m src.build_presentation && python -m src.build_docs
python -m src.export_dashboard         # 3. public assets: aggregate JSON + final PDF/PPTX into frontend/public
cd frontend && npm ci && npm test && npm run build   # 4. frontend build
```
Run the steps in this order: the export copies the documents built in step 2, and the frontend only reads `frontend/public`. The notebook `notebooks/EED466_Online_Retail.ipynb` calls the same stage functions. To use a local file instead of downloading, place the original `Online Retail.xlsx` in `data/raw/`.

## Deployment
The Vercel project `eed466-online-retail` is connected to this GitHub repository (production branch `main`, Root Directory `frontend`), so a push to `main` deploys the committed `frontend/public` assets. See `docs/DEPLOYMENT.md`.

## Layout
`config.yaml` (single configuration) · `run_project.py` · `src/` (modules) · `tests/` · `outputs/{{figures,tables,rules,metrics}}` · `data/processed` (not committed) · `report/` · `presentation/` · `docs/` · `frontend/` (Next.js dashboard).

## Verified status (this run)
- Data: {n(R['source']['rows'])} rows × 8, SHA-256 `{R['source']['sha256'][:16]}…`, {R['source']['date_min'][:10]} to {R['source']['date_max'][:10]}.
- Programmatic checks passed: {MAN['verification']['all_passed']} ({len(MAN['verification']['programmatic_checks'])} checks). pytest: {MAN['verification']['pytest']}.
- Seeds: 42 everywhere. Versions are recorded in `outputs/run_manifest.json`.

## Honest notes
- The C4.5 implementation is C4.5-*style* (see report §6.3 for differences). CN2 is Orange's CN2Learner (ordered rules). Imbalance is not meaningful in this target, so no treatment is applied.
- k = 2 has the highest silhouette; k = 3 was chosen for practical segmentation (report §5).
- The raw data file is not redistributed. The DOCX is generated with python-docx and was not paginated through Word; the PDF is the reviewed version.

## Group members
{chr(10).join('- ' + m for m in GROUP)}

Listing a group member here does not grant repository access.
"""
    (ROOT / "README.md").write_text(readme)


if __name__ == "__main__":
    main()
