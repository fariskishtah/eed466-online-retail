"""Create and execute notebooks/EED466_Online_Retail.ipynb. The notebook only CALLS the reusable modules
(via run_project stage functions) and explains/displays their saved outputs.   python -m src.build_notebook"""
import nbformat as nbf
from nbclient import NotebookClient
from .reporting import ROOT

md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell


def build(execute=True):
    c = []
    c.append(md("# EED466 Term Project – Online Retail\n"
                "Business narrative: *understand sales patterns, identify customer segments, predict near-term repeat purchasing, and discover products commonly bought together.*\n\n"
                "This notebook **calls the reusable modules in `src/`** through the stage functions of `run_project.py`; it does not re-implement them. "
                "Each section runs one stage, then displays saved tables/figures and explains them. Everything uses `config.yaml` and seed 42. "
                "Numbers shown are read from the files the stages just wrote."))
    c.append(code("import sys, os, json\nsys.path.insert(0, os.path.abspath('..')); os.chdir(os.path.abspath('..'))\n"
                  "import pandas as pd\nfrom IPython.display import Image, display, Markdown\n"
                  "import run_project as rp\npd.set_option('display.width', 200); pd.set_option('display.max_columns', 30)\n"
                  "ctx = rp.new_context()\n"
                  "def show(name, n=20): display(pd.read_csv(f'outputs/tables/{name}.csv').head(n))\n"
                  "def fig(name, w=700): display(Image(f'outputs/figures/{name}.png', width=w))"))
    c.append(md("## 1. Data understanding, quality audit and analysis views\n"
                "`stage_data` downloads (if needed) and loads the **original** file with identifiers as strings, audits quality, and builds three views: "
                "A audited ledger, B positive purchases, C identified-customer purchases. Rows are invoice *lines*, not orders."))
    c.append(code("rp.stage_data(ctx)\nprint(json.dumps({k: ctx['res']['source'][k] for k in ['sha256','rows','date_min','date_max','rows_match_advertised']}, indent=1))\n"
                  "show('missing_values'); show('cleaning_audit'); show('nonmerch_codes', 12); show('outlier_reversals')"))
    c.append(md("**Reading the audit.** Missing `CustomerID` lines are kept for sales analyses and baskets but excluded from customer analyses. Exact duplicates are removed under a stated assumption and the effect is quantified below. "
                "`LineAmount` is GBP revenue-like value – never profit."))
    c.append(code("print(json.dumps(ctx['res']['duplicate_effect'], indent=1)); print({k: round(v,2) for k,v in ctx['res'].items() if k.endswith('_gbp')})"))
    c.append(md("## 2. Preprocessing demonstrations\nSimple random sampling (without replacement), equal-frequency vs equal-width discretisation, Min-Max vs Z-score, and the transformation-to-analysis mapping."))
    c.append(code("rp.stage_preprocessing(ctx)\nshow('sampling_comparison'); show('discretisation_monetary'); fig('discretisation_comparison', 600); show('normalisation_demo'); show('transformation_mapping')"))
    c.append(md("## 3. Star schema and OLAP cube\nFactSales + DimDate (Year→Quarter→Month→Day), DimProduct, DimCustomer (unknown member), DimCountry. Slice, dice, roll-up and drill-down use pandas group-bys; "
                "AOV = sales / distinct invoices at the same grain. **December 2011 is a partial month (9 of 31 days).**"))
    c.append(code("rp.stage_olap(ctx)\nfig('star_schema', 600); print(ctx['res']['olap_cells'])\nfor t in ['olap_slice','olap_dice','olap_rollup_quarter','olap_drill_month']: print(t); show(t)\nfig('olap_monthly_sales'); fig('olap_country'); fig('olap_top_products', 550)\nprint(json.dumps({k:v for k,v in ctx['res']['olap_findings'].items() if not isinstance(v, list)}, indent=1, default=str))"))
    c.append(md("## 4. Similarity, K-means and the PCA extension\nRFM (Frequency = distinct invoices) → `log1p` → `StandardScaler`. Distances are shown for four customers only (no full matrix). "
                "k is chosen by a rule fixed beforehand (best silhouette among k≥3 with every cluster ≥3%); the report states that k=2 has a higher silhouette. PCA is for visualisation only."))
    c.append(code("rp.stage_clustering(ctx)\nprint(ctx['res']['rfm']); show('rfm_skewness'); show('distance_demo'); show('kmeans_sweep'); print(ctx['res']['kmeans'])\nfig('kmeans_k_selection', 650); show('cluster_profile'); fig('cluster_shares', 600)\nshow('pca_explained_variance'); fig('pca_clusters', 500)"))
    c.append(md("## 5. Classification: target, leakage control, C4.5-style tree, CN2 (Orange), evaluation, simplification, imbalance\n"
                "Target: *will an existing customer make ≥1 positive purchase in [2011-09-01, 2011-10-31) (60 days)?* Features use only rows before the cutoff. "
                "Our C4.5-style tree is **not** sklearn CART; CN2 is Orange's implementation. Validation chooses hyper-parameters and variants; the test set is used once."))
    c.append(code("rp.stage_classification(ctx)\nclf = ctx['res']['classification']\nprint(json.dumps(clf['dataset_info'], indent=1)); show('class_distribution_by_split'); print(clf['imbalance'])"))
    c.append(code("print(open('outputs/rules/c45_tree.txt').read()); fig('c45_tree', 900); show('c45_rules_original', 16)"))
    c.append(md("*Rule precision* is accuracy inside one rule's coverage; it is not the classifier's accuracy. For CN2, *effective coverage* only counts rows not already captured by earlier rules."))
    c.append(code("cn = pd.read_csv('outputs/tables/cn2_rules_original.csv'); display(cn[cn.dataset=='train_original'].drop(columns='dataset'))"))
    c.append(code("show('tuning_grid_validation', 30); show('model_comparison', 30); fig('confusion_matrices_test', 550)"))
    c.append(md("### Rule simplification and class imbalance\nAcceptance criterion fixed before test evaluation: whole-list validation macro-F1 drop ≤ 0.005 and rule Laplace precision drop ≤ 0.03. "
                "Imbalance criterion fixed in `config.yaml` (minority share < 35%); oversampling is applied to **training only** and run here as a sensitivity check."))
    c.append(code("show('rule_simplification_log', 20); print(clf['variant_selection']); print(clf['oversampling'])"))
    c.append(md("## 6. Association analysis\nBasket = one invoice of positive merchandise lines; repeated lines collapse; single-item invoices stay in the denominator. FP-Growth on a sparse matrix; metrics re-checked from counts."))
    c.append(code("rp.stage_association(ctx)\nprint({k: v for k, v in ctx['res']['association'].items()})\nshow('association_threshold_counts'); show('association_top_rules', 10); show('association_manual_verification'); fig('association_scatter', 450)"))
    c.append(md("## 7. Verification\nProgrammatic consistency checks (the pytest suite is run separately: `python -m pytest -q tests`)."))
    c.append(code("checks = rp.verify(ctx)\ndisplay(pd.Series(checks, name='passed').to_frame())\nassert all(checks.values())"))
    c.append(md("## 8. Conclusions\nSee `report/EED466_Technical_Report.pdf` for the integrated discussion, limitations and references. Key cautions: single retailer/year, partial December 2011, "
                "fixed-cutoff evaluation on one held-out sample, validation reuse for tuning, and C4.5/CN2 variants that differ from the originals."))
    nb = nbf.v4.new_notebook(cells=c)
    nb.metadata["kernelspec"] = {"name": "eed466", "display_name": "EED466 (venv)", "language": "python"}
    path = ROOT / "notebooks" / "EED466_Online_Retail.ipynb"
    if execute:
        NotebookClient(nb, timeout=900, kernel_name="eed466", resources={"metadata": {"path": str(ROOT / "notebooks")}}).execute()
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}   # portable name after execution
    nbf.write(nb, path)
    return path


if __name__ == "__main__":
    print(build())
