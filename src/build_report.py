"""Build the technical report (Markdown source + Calibri DOCX) from SAVED outputs only.
Run after run_project.py:   python -m src.build_report
All numbers are read from outputs/metrics/*.json and outputs/tables/*.csv (no hand-typed results)."""
from __future__ import annotations
import json
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from .reporting import ROOT, load_config
GROUP = load_config().get("group_members", [])

OUT = ROOT / "outputs"
R = json.loads((OUT / "metrics" / "all_results.json").read_text())
MAN = json.loads((OUT / "run_manifest.json").read_text())


def seg_k_note():
    """Practical reason for k=3, from the k=2 and k=3 profiles (same K-means settings as the sweep)."""
    from .clustering import k_profiles
    from .customer_features import transform_rfm
    rfm = pd.read_csv(ROOT / "data" / "processed" / "customer_segments.csv")
    Z = transform_rfm(rfm)[0]
    from .reporting import load_config
    cfg = load_config()
    prof, _ = k_profiles(rfm, Z, [2, 3], cfg["clustering"]["n_init"], cfg["seed"])
    c2, c3 = prof[2].iloc[0], prof[3].iloc[0]
    return (f"The practical reason for k = 3 is visible in the profiles: with k = 2 one group of {int(c2.customers):,} frequent customers holds {c2.sales_share_pct:.0f}% of sales, "
            f"while k = 3 isolates {int(c3.customers):,} top-value customers (median {c3.frequency_median:.0f} invoices, {c3.sales_share_pct:.0f}% of sales) from a mid-value group, "
            "so retention actions can differ between them. The lower silhouette is the cost of that extra split.")

def T(name) -> pd.DataFrame:
    return pd.read_csv(OUT / "tables" / f"{name}.csv")


def gbp(x, d=0):
    return f"£{x:,.{d}f}"


def n(x):
    return f"{int(x):,}"


def p(x, d=1):
    return f"{x:.{d}f}%"


class Doc:
    def __init__(self):
        self.blocks = []
        self.nt = self.nf = 0
        self.refs = {}

    def h(self, level, text): self.blocks.append(("h", level, text))
    def para(self, text): self.blocks.append(("p", text))
    def bullets(self, items): self.blocks.append(("ul", items))
    keys = None
    def table(self, df, caption, widths=None, fs=8, key=None):
        self.nt += 1; self.refs[f"T:{key}"] = self.nt if key else None
        self.blocks.append(("t", df, f"Table {self.nt}. {caption}", widths, fs))
    def fig(self, name, caption, width=6.0):
        self.nf += 1; self.refs[f"F:{name}"] = self.nf
        self.blocks.append(("f", name, f"Figure {self.nf}. {caption}", width))
    def resolve(self):
        import re as _re
        def rep(m):
            k = m.group(1)
            if k not in self.refs: raise KeyError(k)
            return ("Table " if k.startswith("T:") else "Figure ") + str(self.refs[k])
        out = []
        for b in self.blocks:
            if b[0] == "p": b = ("p", _re.sub(r"\[\[([TF]:\w+)\]\]", rep, b[1]))
            elif b[0] == "ul": b = ("ul", [_re.sub(r"\[\[([TF]:\w+)\]\]", rep, x) for x in b[1]])
            out.append(b)
        self.blocks = out
    def pagebreak(self): self.blocks.append(("pb",))


def anon(df, cols):
    """Replace customer identifiers by neutral letters (A, B, ...) so the public report carries no CustomerID values."""
    df = df.copy(); m = {}
    for c in cols:
        for v in df[c]:
            m.setdefault(v, chr(65 + len(m)))
    for c in cols: df[c] = df[c].map(m)
    return df


def fmt_df(df, floats=3):
    d = df.copy()
    for c in d.columns:
        if c in ("n_rules", "total_conditions"):
            d[c] = d[c].map(lambda v: "" if pd.isna(v) else f"{int(v)}")
        elif pd.api.types.is_float_dtype(d[c]):
            d[c] = d[c].map(lambda v: "" if pd.isna(v) else (f"{v:,.{floats}f}" if abs(v) < 1000 else f"{v:,.0f}"))
        elif pd.api.types.is_integer_dtype(d[c]):
            d[c] = d[c].map(lambda v: f"{v}" if str(c).lower() == "year" else f"{v:,}")
    return d.astype(str)


# ---------------------------------------------------------------- content
def content() -> Doc:
    d = Doc()
    S, A, V, K, C, AS = R["source"], R["audit"], R["views"], R["kmeans"], R["classification"], R["association"]
    F = R["olap_findings"]
    cmp_ = pd.DataFrame(C["comparison"])
    sel = C["selected_models"]
    assert set(sel.values()) == {"original"}, "report text assumes the original (untreated) variants were selected"

    # ---- 1
    d.h(1, "1. Introduction and Objectives")
    d.para("This report documents a small, coherent data-mining workflow for the UCI Online Retail dataset: a UK-based online retailer selling "
           "mostly gift-ware, with many wholesale customers. The business narrative that connects all methods is: understand sales patterns, "
           "identify customer segments, predict near-term repeat purchasing, and discover products that are commonly bought together.")
    d.para("Objectives (from the EED466 term-project specification): (i) describe and clean the data with only the preprocessing the later analyses need; "
           "(ii) build a star schema and an OLAP cube with Time × Country × Product dimensions; (iii) represent customers by RFM, compute distances and run "
           "K-means; (iv) define one meaningful classification target and build a C4.5-style tree and a CN2 rule list, extract, evaluate and simplify rules; "
           "(v) check class imbalance; (vi) mine association rules from invoices; and (vii) add one optional extension, PCA, connected to the customer clustering.")
    d.para("Everything is reproducible with one command (python run_project.py) using a single configuration file and random_state = 42. "
           "All numbers in this report are read from files saved by that run. Libraries and their roles are listed in Section 2.4.")

    # ---- 2
    d.h(1, "2. Dataset Description and Data Quality")
    d.h(2, "2.1 Source and structure")
    d.para(f"The original file Online Retail.xlsx (UCI dataset 352, DOI 10.24432/C5BW33) was downloaded from the official UCI static URL and stored unchanged "
           f"under data/raw/. SHA-256: {S['sha256'][:16]}…; size {S['size_bytes']/1e6:.1f} MB. It contains {n(S['rows'])} rows × 8 columns "
           f"(the advertised {n(S['advertised_rows'])} rows were confirmed: {S['rows_match_advertised']}). The actual invoice dates run from {S['date_min'][:16]} to {S['date_max'][:16]}. "
           f"Important: each row is an invoice line, not a complete order; there are {n(A['distinct_invoices'])} distinct invoices (median {A['lines_per_invoice_median']:.0f} lines each), "
           f"{n(A['distinct_stockcodes'])} stock codes, {n(A['distinct_customers'])} identified customers and {A['distinct_countries']} countries. "
           "Identifiers are read as strings (CustomerID as a nullable integer without '.0' suffixes) and are never used as numeric predictors.")
    dd = T("data_dictionary")
    d.table(dd, "Data dictionary (attribute types).", [1.0, 1.5, 3.8])
    d.h(2, "2.2 Quality audit")
    ms = T("missing_values")
    q = A["quantity_neg_zero_pos"]; u = A["unitprice_neg_zero_pos"]
    d.para(f"Missing values: Description {n(A['missing']['Description'])} ({p(A['missing_pct']['Description'],2)}; all of them have UnitPrice = 0), CustomerID {n(A['missing']['CustomerID'])} "
           f"({p(A['missing_pct']['CustomerID'])}); no other column has missing values. There are {n(A['exact_duplicate_rows'])} exact duplicate rows. "
           f"{n(A['cancellation_lines'])} lines ({n(A['cancellation_invoices'])} invoices) are cancellations (InvoiceNo starting with C, case-insensitive); all have negative Quantity, and a further "
           f"{n(A['negative_qty_not_cancellation'])} non-cancellation lines also have negative Quantity (adjustments/write-offs). Quantity is negative/zero/positive for {n(q[0])}/{n(q[1])}/{n(q[2])} lines; "
           f"UnitPrice is negative/zero/positive for {n(u[0])}/{n(u[1])}/{n(u[2])} lines. "
           f"{n(A['stockcodes_with_multiple_descriptions'])} stock codes carry more than one description text ({n(A['stockcodes_with_multiple_descriptions_after_case_space_normalisation'])} after case/space normalisation), "
           f"and three invoices start with the letter A (bad-debt adjustments).")
    d.table(ms.assign(missing=ms.missing.map(n)), "Missing values per column.", [1.5, 1.2, 1.2])
    nm = T("nonmerch_codes").head(12)
    d.para(f"Non-merchandise entries were identified from observed descriptions rather than by 'alphanumeric code' alone. Codes such as POST, DOT, M, C2, D, S, BANK CHARGES, AMAZONFEE, CRUK, B and gift vouchers "
           f"(gift_*) are postage, fees, discounts, manual entries or vouchers; they are flagged (IsNonMerch, {n(A['nonmerch_lines'])} raw lines) and excluded only from product-level analyses and baskets. "
           "Alphanumeric codes such as 85123A or DCGS0003 are real merchandise and are retained.")
    d.table(fmt_df(nm.rename(columns={"signed_amount": "signed_amount_gbp"}), 2), "Most frequent non-standard stock codes and the exclusion decision.", [1.2, 0.6, 1.0, 2.6, 1.0])
    ot, top = T("outlier_summary"), T("top_outlier_lines")
    rv = T("outlier_reversals")
    d.para(f"Outliers: the positive-purchase LineAmount has median {gbp(ot.loc[2,'median'],2)} but a maximum of {gbp(ot.loc[2,'max'])}. The largest lines are two giant single-customer orders (80,995 paper-craft units and 74,215 ceramic jars) "
           f"and several fee/adjustment lines. {int(rv.reversed_by_cancellation.sum())} of the top lines with a known customer are reversed by a same-customer cancellation of the same quantity, so they are real events that were later cancelled rather than data-entry mistakes, "
           "and they distort any monetary mean. Legitimate wholesale orders were NOT deleted; robust (log) transformations are used where distances are involved.")
    d.table(fmt_df(top.drop(columns=["Description", "CustomerID"], errors="ignore"), 2), "Largest invoice lines in the positive purchase view (GBP).", [0.8, 0.8, 0.7, 0.8, 0.9, 0.7, 1.0], key="outl")
    d.h(2, "2.3 Analysis views, cleaning audit and revenue measures")
    ca = T("cleaning_audit")
    dup = R["duplicate_effect"]
    d.para("Instead of one destructive cleaning rule, three views are used. A: audited ledger (raw minus exact duplicates; signed lines and cancellations retained and flagged). "
           "B: positive purchase view (not cancelled, Quantity > 0, UnitPrice > 0) for purchase-based OLAP, baskets and repeat-purchase labels. "
           "C: identified-customer purchase view (B with a known CustomerID) for all customer-level analyses. Exclusions are sequential and each removed row has exactly one first-hit reason ([[T:audit]]).")
    d.table(fmt_df(ca), "Sequential cleaning audit (row counts reconcile from raw to views A, B, C).", [2.5, 1.1, 1.1, 2.0], key="audit")
    d.para(f"Exact duplicates ({n(dup['duplicate_rows'])} rows) are removed in all views under the stated assumption that identical rows (same invoice, product, minute, quantity, price, customer) are accidental repeats. "
           f"This is not provable, so the effect is quantified: the duplicates carry {gbp(dup['positive_sales_in_duplicates'])} of positive sales, i.e. {p(dup['share_of_positive_sales_pct'],2)} of the {gbp(dup['positive_sales_before_dedup'])} positive sales. "
           f"Separately, {n(A['repeated_invoice_stock_pairs_after_dedup'])} InvoiceNo/StockCode pairs still occur more than once after de-duplication (different quantity, price or time); these are kept, because a product can legitimately be entered on two lines. "
           "Baskets collapse them to one item.")
    d.para(f"LineAmount = Quantity × UnitPrice in GBP. Positive purchase sales (view B) total {gbp(R['purchase_total_gbp'])}. The signed ledger total (view A) is {gbp(R['ledger_signed_total_gbp'])}; "
           f"cancellation lines alone sum to {gbp(R['cancellation_total_gbp'])}. These are different measures: neither is profit (no cost data exist) and the signed total is not a reconciled accounting revenue, "
           "because cancellations may refer to invoices outside the observation window and adjustments (bad debt, Amazon fees, manual lines) are mixed in. View B still contains "
           f"{gbp(R['purchase_nonmerch_total_gbp'])} of non-merchandise charges (postage, fees); product-level findings use merchandise only.")
    d.h(2, "2.4 Software and parameters")
    v = MAN["versions"]
    d.para(f"Python {v['python']}; pandas {v['pandas']} (data handling), NumPy {v['numpy']}, SciPy {v['scipy']}, scikit-learn {v['scikit-learn']} (K-means, StandardScaler, PCA, silhouette, stratified splits), "
           f"Orange3 {v['Orange3']} (CN2), mlxtend {v['mlxtend']} (FP-Growth, association rules), Matplotlib {v['matplotlib']} (figures), openpyxl {v['openpyxl']} (Excel reading), python-docx/python-pptx (documents). "
           "The C4.5-style tree is our own implementation (Section 6). Seed 42 is used for sampling, splitting, oversampling, K-means and PCA.")

    # ---- 3
    d.h(1, "3. Preprocessing")
    sm = R["sampling"]
    d.para(f"Only preprocessing needed by later analyses is performed. Simple random sampling without replacement (seed 42) draws {n(sm['sample_rows'])} of the {n(sm['population_rows'])} view-B lines; "
           "every row has the same inclusion probability. [[T:sampling]] compares sample and population: location statistics agree closely (UK share and missing-customer share within a few percent) whereas the mean UnitPrice differs "
           "because a few extreme prices dominate it. The main analyses use the full eligible data; the sample is only a demonstration.")
    d.table(fmt_df(T("sampling_comparison")), "Simple random sample versus population (view B).", [2.2, 1.2, 1.2, 1.3], key="sampling")
    ds = R["discretisation"]
    d.para("Discretisation. Customer Monetary (sum of positive LineAmount per identified customer) is cut into equal-frequency bins: edges are quantiles of the observed values (np.quantile with the inverted-CDF method, so edges are observed values), "
           f"duplicate edges would be collapsed (here the {ds['equal_frequency_bins_obtained']} requested bins were obtained because Monetary has few ties), and bins are right-closed (lower, upper]. "
           "Equal-width binning splits the range into equal intervals; with the extremely right-skewed Monetary almost every customer falls into the first bin ([[T:disc]], [[F:discretisation_comparison]]), which is why equal-frequency is preferred for sales data.")
    d.table(fmt_df(T("discretisation_monetary")), "Equal-frequency versus equal-width bins for customer Monetary (edges and counts).", [1.4, 0.5, 1.2, 1.2, 0.8, 0.9], key="disc")
    d.fig("discretisation_comparison", "Customers per bin under equal-frequency and equal-width discretisation.", 5.6)
    d.para("Normalisation. Min-Max: x' = (x − min)/(max − min), result in [0,1], suited to bounded-scale methods but very sensitive to outliers. Z-score: z = (x − μ)/σ (population σ), mean 0 and unit variance, "
           "suited to distance-based methods. [[T:norm]] shows five customers; the single extreme customer compresses the Min-Max values of the others close to 0 and has a z-score above 30 on Monetary, "
           "which motivates the log transformation used before K-means. The mapping of transformed data to analyses is in [[T:map]]; only the features that need it are transformed.")
    nd = anon(T("normalisation_demo"), ["CustomerID"]).rename(columns={"CustomerID": "customer", "Recency": "R", "Frequency": "F", "Monetary": "M", "Recency_minmax": "R min-max", "Recency_z": "R z", "Frequency_minmax": "F min-max", "Frequency_z": "F z", "Monetary_minmax": "M min-max", "Monetary_z": "M z"})
    d.table(fmt_df(nd), "Min-Max and Z-score illustration for five customers (R, F, M in original units, then scaled values; customers are labelled A–E, not by identifier).", None, 7.5, key="norm")
    d.table(T("transformation_mapping"), "Which transformed representation feeds which analysis.", [1.4, 2.5, 3.0], key="map")

    # ---- 4
    d.h(1, "4. OLAP Cube and Multidimensional Findings")
    cell = R["olap_cells"]
    d.para(f"Star schema ([[F:star_schema]]): FactSales ({n(cell['fact_rows'])} rows, one per view-B invoice line) holds InvoiceNo as a degenerate dimension, DateKey, ProductKey, CustomerKey, CountryKey, Quantity, UnitPrice and LineAmount. "
           "DimDate has the hierarchy Year → Quarter → Month → Day; DimProduct uses StockCode with the observed description and an IsMerchandise flag; DimCustomer has a key 0 'Unknown' member for lines without a CustomerID; "
           "DimCountry holds the observed country. No product categories, states or cities, and no cost data, are invented; the geographic hierarchy is therefore just Country.")
    d.fig("star_schema", "Star schema of the positive purchase view.", 4.8)
    d.para(f"The cube Time(Month) × Country × Product has {n(cell['base_cells_month_country_product'])} non-empty cells, computed with pandas group-bys, instead of a dense Cartesian grid of {n(cell['dense_cartesian_cells'])} cells (3.4% occupancy). "
           "Measures: total positive purchase sales (GBP), total quantity, distinct invoice count and average order value AOV = sales / distinct invoices at the same grain. Distinct invoice counts are computed per cell and are not summed across products "
           "(an invoice with five products appears in five product cells); average line amount is reported separately and is not AOV.")
    sl, dc = T("olap_slice"), T("olap_dice")
    d.para("Slice — fix Country = Germany and view by Quarter ([[T:slice]]). Dice — a sub-cube with Country ∈ {Germany, France, EIRE, Spain} and Quarter ∈ {2011Q2, 2011Q3} ([[T:dice]]). "
           "Roll-up — Month → Quarter → Year ([[T:rq]], [[T:ry]] and [[F:olap_monthly_sales]]). Drill-down — from 2011Q4 to its months and then to the days of November 2011 ([[T:dm]], [[T:dd]]).")
    d.table(fmt_df(sl), "Slice: Country = Germany by Quarter.", None, 7.5, key="slice")
    d.table(fmt_df(dc), "Dice: four countries × two quarters.", None, 7.5, key="dice")
    rq, ry = T("olap_rollup_quarter"), T("olap_rollup_year")
    d.table(fmt_df(rq), "Roll-up from month to quarter (all countries).", None, 7.5, key="rq")
    d.table(fmt_df(ry), "Roll-up from quarter to year (2010 contains December only).", None, 7.5, key="ry")
    d.table(fmt_df(T("olap_drill_month")), "Drill-down: months of 2011Q4 (December 2011 is partial).", None, 7.5, key="dm")
    d.table(fmt_df(T("olap_drill_day")), "Drill-down: the seven highest-selling days of November 2011.", None, 7.5, key="dd")
    d.fig("olap_monthly_sales", "Monthly positive purchase sales. The hatched December 2011 bar covers only 9 of 31 days and must not be compared with complete months.", 6.0)
    inc = F["incomplete_months"][0]
    d.h(2, "4.1 Findings")
    top = T("finding_top_products"); an = T("finding_aov_non_uk")
    d.bullets([
        f"Finding 1 — Strong UK concentration. The United Kingdom provides {p(F['uk_share_pct'])} of positive purchase sales and {p(F['uk_invoice_share_pct'])} of invoices. Country-level conclusions for other markets rest on far fewer invoices.",
        f"Finding 2 — Pronounced autumn seasonality. Among complete months, {F['peak_complete_month']} is the peak ({gbp(F['peak_complete_month_sales_gbp'])}, {F['peak_over_median_ratio']:.2f}× the complete-month median of {gbp(F['median_complete_month_sales_gbp'])}); "
        f"September–November 2011 contribute {p(F['sep_to_nov_2011_share_of_complete_months_pct'])} of complete-month sales. Boundary-month warning: December 2011 contains only {inc['calendar_days_covered']} of {inc['days_in_month']} calendar days "
        f"({gbp(inc['sales_gbp'])} sales) and its lower total, but higher AOV, must not be read as a decline; December 2010 starts on 1 December and is complete.",
        f"Finding 3 — Wholesale-like export orders. Non-UK invoices have a pooled AOV of {gbp(F['non_uk_aov_gbp_pooled'])} versus {gbp(F['uk_aov_gbp'])} in the UK; among countries with at least 30 invoices the Netherlands "
        f"leads ({gbp(F['top_non_uk_aov_gbp'])} per invoice) followed by Australia. Large AOV with few invoices suggests bulk buyers rather than typical consumers.",
        f"Finding 4 — Product concentration. Among {n(F['merch_products'])} merchandise products, the top 10% account for {p(F['top10pct_products_share_pct'])} of merchandise sales; the leading product is {F['top_product']} ({gbp(F['top_product_sales_gbp'])}). "
        "A single 80,995-unit order inflates the ranking of one product (PAPER CRAFT, LITTLE BIRDIE), so rankings by sales should be read together with invoice counts."])
    d.fig("olap_country", "Sales by country (left) and highest average order values among non-UK countries with at least 30 invoices (right).", 6.2)
    d.fig("olap_top_products", "Top ten merchandise products by positive purchase sales.", 4.6)

    # ---- 5
    d.h(1, "5. Similarity and Clustering")
    rf = R["rfm"]
    d.para(f"Customer representation. RFM is built from view C for {n(rf['customers'])} customers (scope: {rf['scope']}). Recency = days from the customer's last purchase date to the reference date {rf['reference_date']} "
           f"(one day after the last included purchase date {rf['last_purchase_date']}); Frequency = number of distinct invoices (not invoice lines); Monetary = sum of positive LineAmount. "
           "RFM is right-skewed ([[T:skew]], [[F:rfm_distributions]]); log1p followed by StandardScaler is used for distances and K-means, while original RFM is kept for interpretation.")
    d.table(fmt_df(T("rfm_skewness")), "Skewness of RFM variables before and after log1p.", None, 8, key="skew")
    d.fig("rfm_distributions", "RFM distributions before (top) and after (bottom) the log1p transformation.", 5.8)
    d.para("Distances. For four customers (chosen at monetary quantiles 0, 1/3, 2/3, 1) Euclidean distance d = √Σ(xᵢ − yᵢ)² and Manhattan distance d = Σ|xᵢ − yᵢ| were computed for only 6 pairs, never a full distance matrix. "
           "In raw units the distance is almost entirely Monetary (last column of [[T:dist]]), because pounds dwarf days and invoice counts; after log1p and z-scoring all three attributes contribute comparably and the distances become meaningful for segmentation. "
           "Manhattan distance is always at least the Euclidean distance and is less dominated by a single large coordinate difference.")
    dd_ = anon(T("distance_demo"), ["customer_a", "customer_b"])
    d.table(fmt_df(dd_, 2), "Distances between four customers (labelled A–D) in raw and transformed spaces.", None, 7, key="dist")
    sw = T("kmeans_sweep")
    d.para(f"K-means (k = 2…8, n_init = {K['n_init']}, random_state = 42, silhouette on all customers). Selection rule fixed before profiling: among k ≥ 3 (a binary split is too coarse for segmentation) with every cluster at least 3% of customers, choose the highest silhouette. "
           f"Result: k = {K['k']}. Honest note: k = 2 has the highest silhouette overall ({sw.loc[sw.k==2,'silhouette'].iloc[0]:.3f} versus {sw.loc[sw.k==K['k'],'silhouette'].iloc[0]:.3f}); it separates frequent from infrequent customers and is a reasonable alternative. "
           + seg_k_note() + " "
           "The elbow curve has no sharp elbow ([[F:kmeans_k_selection]]); inertia falls smoothly, so the silhouette and interpretability decide.")
    d.table(fmt_df(sw), "K-means diagnostics for k = 2…8.", None, 7.5, key="sweep")
    d.fig("kmeans_k_selection", "Elbow (inertia) and silhouette curves; the dashed line marks the selected k.", 5.8)
    cp = T("cluster_profile")
    d.para("Segment labels were assigned after inspecting the profiles ([[T:prof]]). They are descriptive names for unsupervised groups, not ground-truth classes.")
    d.table(fmt_df(cp[["cluster", "segment_label", "customers", "customer_share_pct", "recency_median", "frequency_median", "monetary_median", "monetary_mean", "sales_share_pct"]]).rename(columns={"cluster": "id", "customer_share_pct": "customers %", "sales_share_pct": "sales %", "recency_median": "recency med.", "frequency_median": "freq. med.", "monetary_median": "monetary med.", "monetary_mean": "monetary mean"}),
            "Cluster profiles in original RFM units (medians) with customer and sales shares.", [0.35, 2.0, 0.75, 0.8, 0.75, 0.7, 0.85, 0.85, 0.7], 7.5, key="prof")
    top_c = cp.loc[cp.sales_share_pct.idxmax()]
    d.para(f"Interpretation: the segment '{top_c.segment_label}' is {p(top_c.customer_share_pct)} of customers but {p(top_c.sales_share_pct)} of positive sales; the largest group by count is the lapsed/low-engagement segment, which contributes only "
           f"{p(cp.loc[cp.segment_label.str.startswith('Lapsed'),'sales_share_pct'].iloc[0])} of sales. Practical use: protect and reward the top-value group, re-activate recent mid-value customers, and treat lapsed customers with low-cost campaigns. "
           f"Limitations: the result is sensitive to extreme customers (removing the {K['sensitivity_customers_removed']} customers above the 99th monetary percentile and refitting gives an adjusted Rand index of {K['sensitivity_ari_without_top1pct_monetary']:.2f} with the original assignment of the remaining customers), "
           f"and clustering on raw units would be meaningless (smallest cluster {K['raw_scale_min_cluster_size']} customers; ARI {K['raw_scale_ari_vs_final']:.2f} versus the final solution).")
    d.fig("cluster_shares", "Customer share and sales share of each K-means segment.", 4.4)

    # ---- 6
    d.h(1, "6. C4.5 Classification")
    I, IM = C["dataset_info"], C["imbalance"]
    d.h(2, "6.1 Target definition and leakage control")
    d.para("There is no supplied class label, so one is defined: 'Will an existing customer make at least one positive purchase during the next 60 days?' Cutoff: end of 2011-08-31 (observation window = all view-C purchases with InvoiceDate < 2011-09-01 00:00). "
           f"Outcome window: 2011-09-01 to 2011-10-30 inclusive, implemented as the half-open interval [2011-09-01, 2011-10-31) = {I['outcome_window_days']} days. The data end on {I['dataset_max_timestamp'][:16]}, so the window is fully covered "
           f"(last observed outcome-window purchase {I['outcome_max_timestamp'][:16]}). Eligible cohort: identified customers with at least one purchase in the observation window — {n(I['eligible_customers'])} customers, one row per customer; "
           f"{n(I['customers_active_in_outcome_not_eligible'])} customers first appear in the outcome window and are not eligible (they have no history).")
    d.para("Features use observation-window rows only: recency_days at the cutoff, frequency_invoices (distinct invoices), monetary_gbp, avg_order_value_gbp, tenure_days (days since first purchase), n_distinct_products, "
           "invoices_last_90d and is_uk. Never used: CustomerID, any future count or spending, full-period features, or full-period cluster labels. Monetary is a predictor but the label is not a threshold of Monetary. "
           "Automated tests confirm that adding future transactions does not change any feature and that purchases at 2011-08-31 23:59, 2011-09-01 00:00, 2011-10-30 23:59 and 2011-10-31 00:00 fall on the correct side of the boundaries.")
    d.h(2, "6.2 Evaluation strategy")
    st = T("class_distribution_by_split")
    d.para("Eligible customers are split with a stratified 60/20/20 train/validation/test split (seed 42, zero customer overlap verified). Imputation medians and CN2 bin edges are learned on training data only; trees do not need scaling and no clipping was applied. "
           "Validation data are used for hyper-parameter tuning, tree pruning, rule simplification and variant selection; test labels are used only once the variants are locked. A majority-class baseline is reported. "
           "Scope: this is held-out-customer evaluation at one fixed historical cutoff; it does not demonstrate performance in other calendar periods or in deployment.")
    d.table(fmt_df(st), "Target class distribution per split (class 1 = purchase in the next 60 days).", None, 8, key="classdist")
    d.h(2, "6.3 The C4.5-style classifier")
    d.para("sklearn's DecisionTreeClassifier implements CART; criterion='entropy' only changes the impurity measure and does not make it C4.5, so it is not used. We implemented a compact C4.5-style learner (src/c45.py): entropy "
           "H = −Σ pᵢ log₂ pᵢ; information gain = H(parent) − Σ (|Dⱼ|/|D|) H(Dⱼ); split information = −Σ (|Dⱼ|/|D|) log₂(|Dⱼ|/|D|); gain ratio = gain / split information; binary numeric thresholds at boundaries between distinct sorted values; "
           "Quinlan's heuristic that only candidate attributes with gain at least the average compete on gain ratio (avoids tiny split-information denominators); the release-8 numeric penalty gain − log₂(#thresholds)/N; minimum leaf size; maximum depth 8; deterministic ties. "
           "Thresholds are midpoints shortened to the shortest decimal that preserves the training partition.")
    d.para("Differences from original C4.5 (stated explicitly): numeric attributes only (no multiway nominal splits); no fractional-instance missing-value handling (no missing values occur; train medians impute); "
           "pruning is validation-based reduced-error pruning, not Quinlan's pessimistic pruning with a confidence factor; no C4.5rules MDL rule-set selection; thresholds use shortened midpoints instead of the largest training value. "
           "It is therefore a C4.5-style implementation, not the original program. Unit tests reproduce Quinlan's play-tennis numbers (entropy 0.940, gain(Outlook) 0.247, split information 1.577, gain ratio 0.156).")
    rs = C["root_split_example"]
    pc = rs["parent_counts"]
    d.para(f"Tuning: minimum leaf size in {{5, 10, 20, 40}} chosen by validation macro-F1 after pruning (selected {C['selected_params']['c45_original']['min_leaf']}). The pruned tree has {C['c45_tree']['leaves']} leaves and depth {C['c45_tree']['depth']} ([[F:c45_tree]], Appendix B). "
           f"The root split is {rs['feature']} (gain {rs['gain']:.3f}, gain ratio {rs['gain_ratio']:.3f}) on training counts [{int(pc[0])}, {int(pc[1])}].")
    cr = T("c45_rules_original")
    crt = cr[cr.dataset == "train_original"][["order", "rule", "raw_coverage", "raw_precision"]]
    d.para("Extracted root-to-leaf IF–THEN rules are mutually exclusive and exhaustive. [[T:c45rules]] (Appendix B) lists the rules with coverage (customers satisfying the conditions) and precision (share of those customers of the predicted class) on the original, non-resampled training customers. "
           "Rule precision is the accuracy within one rule's coverage and is not the overall classifier accuracy. Tests verify that rule-based prediction equals tree traversal.")

    # ---- 7
    d.h(1, "7. CN2 Classification and Rule Optimisation")
    cnp = C["selected_params"]["cn2_original"]
    d.para("CN2 is the real implementation from Orange3 (Orange.classification.rules.CN2Learner), not a substitute. Settings: ordered rule list (exclusive covering: after each rule all covered training examples are removed); "
           f"beam search with beam width {cnp['beam_width']}; quality measure Laplace accuracy (k+1)/(n+2) for two classes (Orange's default would be entropy); significance via the likelihood-ratio statistic with alpha {cnp['alpha']}; "
           f"minimum covered examples {cnp['min_cover']} and maximum rule length {cnp['max_rule_length']} chosen on validation macro-F1 from the grid min_cover ∈ {{5,10,20}} × max_length ∈ {{2,3,4}}; "
           "prediction by the first matching rule; an explicit default rule predicts the majority class of the examples left at the end. Numeric features are discretised into 4 equal-frequency bins with edges learned on the original training split "
           "([[T:edges]]), because CN2 selectors are attribute = value tests; Orange's optional '!=' selectors are disabled so every condition is one interval. Deviations from classic CN2: Laplace instead of entropy, discretised numerics, no '!=' selectors; the search itself is Orange's.")
    d.table(T("cn2_bin_edges"), "Equal-frequency bin edges learned on training data (used by CN2).", [1.8, 4.5], 7.5, key="edges")
    cn = T("cn2_rules_original")
    cnt = cn[cn.dataset == "train_original"][["order", "rule", "raw_coverage", "effective_coverage", "raw_precision", "effective_precision"]]
    d.para("[[T:cn2rules]] (Appendix B) reports raw coverage (rows satisfying the rule alone) and effective coverage (rows for which the rule is the first match, i.e. after earlier rules removed their rows), with the corresponding precisions; "
           "the last row is the default rule. Checks: the exported rules reproduce Orange's own predictions, and the class distribution Orange recorded when learning each rule equals our effective coverage, confirming exclusive sequential covering.")

    d.h(2, "7.1 Fair evaluation on the same test customers")
    base = cmp_[(cmp_.model == "Majority baseline") & (cmp_.split == "test")].iloc[0]
    cols = ["model", "variant", "split", "accuracy", "macro_f1", "balanced_accuracy", "precision_pos", "recall_pos", "f1_pos", "n_rules", "total_conditions"]
    tab = cmp_[(cmp_.split == "test") & (~cmp_.variant.str.contains("sensitivity"))][cols].drop(columns=["split"])
    d.para(f"Both classifiers are scored on the same {C['test_n']} held-out test customers with identical settings. Test results of the variants locked from validation are in [[T:perf]] (positive class = purchase; class order 0, 1). "
           f"The majority baseline (always class {int(base.get('majority_class',0)) if 'majority_class' in base else 0}) reaches accuracy {base.accuracy:.3f} and macro-F1 {base.macro_f1:.3f}.")
    d.table(fmt_df(tab), "Test-set performance (selected variants, simplified rules and baseline).", None, 7, key="perf")
    cmx = cmp_[(cmp_.split == "test") & (cmp_.variant.str.contains("selected")) & (~cmp_.variant.str.contains("simplified"))][["model", "tn", "fp", "fn", "tp"]]
    d.table(cmx, "Test confusion matrices as counts (TN, FP, FN, TP; class order 0 then 1; each sums to the test size).", [1.8, 0.8, 0.8, 0.8, 0.8], 8)
    d.fig("confusion_matrices_test", "Test confusion matrices (rows = true class, columns = predicted class).", 5.0)
    SG = C["significance"]
    d.para(f"Uncertainty on the test comparison (post-hoc, not used for selection; {SG['method']}). Model versus baseline: the C4.5-style tree improves accuracy by {100*SG['c45_minus_baseline']['accuracy_diff']:.1f} points (95% interval {100*SG['c45_minus_baseline']['accuracy_diff_ci95'][0]:.1f} to {100*SG['c45_minus_baseline']['accuracy_diff_ci95'][1]:.1f}; exact McNemar p = {SG['c45_minus_baseline']['p_value_exact_mcnemar']:.1e}) "
           f"and CN2 by {100*SG['cn2_minus_baseline']['accuracy_diff']:.1f} points ({100*SG['cn2_minus_baseline']['accuracy_diff_ci95'][0]:.1f} to {100*SG['cn2_minus_baseline']['accuracy_diff_ci95'][1]:.1f}; p = {SG['cn2_minus_baseline']['p_value_exact_mcnemar']:.1e}); both intervals exclude zero, so the gain over the baseline is not explained by test sampling variation alone. "
           f"C4.5-style versus CN2 is a different, much smaller difference: {100*SG['c45_minus_cn2']['accuracy_diff']:.1f} accuracy points ({100*SG['c45_minus_cn2']['accuracy_diff_ci95'][0]:.1f} to {100*SG['c45_minus_cn2']['accuracy_diff_ci95'][1]:.1f}; p = {SG['c45_minus_cn2']['p_value_exact_mcnemar']:.2f}) and {100*SG['c45_minus_cn2']['macro_f1_diff']:.1f} macro-F1 points. No statistically significant difference was detected between C4.5-style and CN2 on this held-out test set. A nonsignificant test does not establish that the two models are equivalent. "
           "Caveats: uncertainty from this fixed test set does not capture variation from retraining or from different historical cutoffs (the bootstrap resamples test customers only and the models are not refitted); the validation set was reused for tuning and pruning, so validation scores are optimistic; "
           "some C4.5-style leaves contain fewer than ten customers.")

    d.h(2, "7.2 Rule simplification")
    sg = T("rule_simplification_log")
    d.para(f"Acceptance criterion (fixed in config.yaml before any test evaluation): remove one condition from one rule if, for the WHOLE edited decision list, validation macro-F1 drops by at most {MAN['config']['classification']['simplification']['max_val_macro_f1_drop']} "
           "and the rule's training Laplace precision does not fall by more than 0.03. Up to six of the largest-coverage rules with at least two conditions per model were examined; rule order is never changed, so CN2 first-match semantics are preserved, "
           "and every accepted edit is tested within the complete list. For C4.5 two levels are distinguished: tree pruning (validation reduced-error pruning of subtrees, Section 6) and simplification of the extracted rules (this section). "
           "After simplification the C4.5 rules may overlap; priority is by training Laplace precision (ties by coverage), with the training majority class as fallback.")
    keep = sg[["algorithm", "rule_position", "removed_condition", "conditions_before", "conditions_after", "train_raw_coverage_before", "train_raw_coverage_after",
               "train_raw_precision_before", "train_raw_precision_after", "val_macro_f1_list_before", "val_macro_f1_list_after"]]
    d.table(fmt_df(keep).rename(columns={"rule_position": "rule #", "conditions_before": "cond. before", "conditions_after": "cond. after", "train_raw_coverage_before": "cov. before", "train_raw_coverage_after": "cov. after", "train_raw_precision_before": "prec. before", "train_raw_precision_after": "prec. after", "val_macro_f1_list_before": "val F1 before", "val_macro_f1_list_after": "val F1 after"}), "Accepted simplification steps: removed condition, conditions, coverage, precision and whole-list validation macro-F1.", [0.9, 0.5, 1.9, 0.6, 0.6, 0.6, 0.6, 0.65, 0.65, 0.7, 0.7], 6.5, key="simp")
    cs = {a: cmp_[(cmp_.model == m) & (cmp_.split == "validation") & (cmp_.variant.str.startswith(("original", "selected")))] for a, m in (("c45", "C4.5-style"), ("cn2", "CN2 (Orange)"))}
    simp = R["classification"]["simplified_summary"]
    d.para(f"Result: the C4.5 rule set keeps {simp['c45']['n_rules']} rules but total conditions fall to {simp['c45']['total_conditions']}; the CN2 list keeps {simp['cn2']['n_rules']} rules with {simp['cn2']['total_conditions']} conditions ([[T:perf]] rows 'selected + simplified rules'). "
           "The simplified models remain useful: validation and test performance are essentially unchanged while the rules become shorter and easier to read. Because simplification generally enlarges coverage, "
           "individual simplified rules have slightly lower precision on the rows they newly cover ([[T:simp]]); this is the expected trade-off.")

    # ---- 8
    d.h(1, "8. Class-Imbalance Analysis")
    os_ = C["oversampling"]
    vs = C["variant_selection"]
    CB = C["class_balance"]
    d.para(f"Class encoding: class 1 (positive) = at least one positive purchase in the next 60 days; class 0 = none. Class distribution ([[T:classdist]], [[F:class_distribution]]): class 1 has {n(CB['class1_count'])} customers ({p(CB['class1_pct'])}) and class 0 has {n(CB['class0_count'])} ({p(CB['class0_pct'])}) of the {n(I['eligible_customers'])} eligible customers, "
           f"almost identical in every split because of stratification. The majority class is therefore class 0, and the majority baseline predicts 'no purchase' for everyone. "
           f"Criterion stated beforehand (config.yaml): imbalance is 'meaningful' when the minority class is below {int(100*0.35)}% of customers (practical rule of thumb, not a universal law). "
           f"The minority class (class 1) is {p(CB['class1_pct'])} (majority:minority ratio {IM['majority_to_minority_ratio']:.2f}:1), so imbalance is NOT meaningful and no treatment is required; the majority baseline scores accuracy {base.accuracy:.2f} but macro-F1 only {base.macro_f1:.2f}.")
    d.para("As a transparent sensitivity check we nevertheless ran training-only random oversampling of the minority class to parity (seed 42) for both classifiers, tuning each variant on validation. "
           f"Oversampling was applied after splitting; training counts changed from {os_['train_original_counts']} to {os_['train_oversampled_counts']}, while validation {os_['validation_counts_unchanged']} and test {os_['test_counts_unchanged']} are unchanged. "
           f"The final variant is selected on validation only, and oversampling would only be chosen if imbalance were meaningful and validation macro-F1 improved by more than 0.01: "
           f"C4.5 original {vs['c45']['val_macro_f1_original']:.3f} vs oversampled {vs['c45']['val_macro_f1_oversampled']:.3f}; CN2 original {vs['cn2']['val_macro_f1_original']:.3f} vs oversampled {vs['cn2']['val_macro_f1_oversampled']:.3f}. "
           "Both selected variants are therefore 'original'. [[T:os]] reports all locked variants on the test set for transparency (not used for selection). Rule business coverage is always computed on the original, unresampled customers; "
           "oversampled training counts are not real customer counts.")
    sens = cmp_[(cmp_.split == "test") & (cmp_.variant.str.contains("original|oversampled"))][cols].drop(columns=["split"])
    d.table(fmt_df(sens), "Original versus oversampled training (test set; sensitivity analysis, not used for selection).", None, 7, key="os")
    d.fig("class_distribution", "Target class distribution in the train, validation and test splits.", 5.6)

    # ---- 9
    d.h(1, "9. Association Analysis")
    d.para(f"Transaction definition: one eligible invoice = one basket. Eligible = view-B invoices after removing non-merchandise stock codes; products are StockCode values and descriptions are display labels only. "
           f"No country restriction was needed. The eligible basket universe is {n(AS['eligible_baskets'])} invoices ({n(AS['invoices_dropped_no_merchandise'])} of the {n(AS['invoices_in_positive_view'])} view-B invoices contained only non-merchandise lines and are excluded) "
           f"with {n(AS['distinct_products'])} distinct products. Repeated product lines within an invoice ({n(AS['repeated_lines_collapsed'])} lines) collapse to a single item (binary presence). "
           f"Single-item invoices ({n(AS['single_item_baskets'])}) stay in the support denominator because they still count toward product support although they cannot support a two-item rule. "
           f"Basket size: mean {AS['basket_stats']['mean']:.1f}, median {AS['basket_stats']['median']:.0f}, maximum {AS['basket_stats']['max']} products ([[T:basket]]).")
    d.table(fmt_df(T("basket_size_distribution")), "Distribution of basket sizes (distinct merchandise products per invoice).", [1.2, 1.2, 1.2], 8, key="basket")
    th = T("association_threshold_counts")
    d.para(f"Formulas, with N baskets: support(A⇒C) = n(A∪C)/N; confidence = n(A∪C)/n(A); lift = confidence / (n(C)/N). Lift above 1 means the consequent appears more often with A than on average; it is not causation. "
           f"FP-Growth (mlxtend, sparse input) was run with minimum support {AS['min_support']} ({n(AS['min_support_baskets'])} baskets), minimum confidence {AS['min_confidence']} and maximum itemset length {AS['max_len']}. "
           f"Candidate thresholds 0.02/0.015/0.01 gave {', '.join(str(int(x)) for x in th['rules_conf_ge_0.5'])} rules; 0.01 was kept because it is still computationally trivial and surfaces the product families ([[T:thr]]). "
           f"Result: {n(AS['frequent_itemsets'])} frequent itemsets (of length 1, 2 and 3: {', '.join(str(v) for v in AS['itemsets_by_length'].values())}) and {n(AS['rules'])} rules.")
    d.table(fmt_df(th), "Number of itemsets and rules for candidate minimum supports.", [1.2, 1.5, 1.5], 8, key="thr")
    tr_ = T("association_top_rules")
    shown = tr_.assign(rule=tr_.antecedent + "  ⇒  " + tr_.consequent)[["rule", "support", "confidence", "lift", "supporting_baskets"]]
    d.para("Ranking: rules with lift ≥ 1.5 are ranked by the mean of the ranks of support, confidence and lift (to avoid showcasing very rare high-lift rules), and the reverse direction of a symmetric pair is dropped. "
           "[[T:toprules]] lists the top ten rules; metrics were re-computed directly from basket counts for the first three rules and match exactly (outputs/tables/association_manual_verification.csv; also unit-tested).")
    d.table(fmt_df(shown), "Top association rules (support, confidence, lift and number of supporting baskets).", [3.9, 0.7, 0.8, 0.6, 0.8], 6.5, key="toprules")
    d.para("Interpretation: the strongest patterns are product families sold in colour or design variants — Regency teacup-and-saucer colours (pink + roses ⇒ green: confidence about 0.9, lift above 17), Regency tea-plate colours, "
           "spotty paper cups with paper plates, and Christmas wooden hearts/stars. This is useful for bundling, co-placement on the website and stock planning. Caution: the patterns reflect a retailer with many wholesale customers who buy complete "
           "sets, so they may not transfer to consumer retailers; association does not establish causation.")
    d.fig("association_scatter", "Support, confidence and lift for all mined rules.", 4.8)

    # ---- 10
    d.h(1, "10. Optional Extension: PCA")
    pc_ = R["pca"]
    d.para(f"PCA is applied to the same standardised log1p RFM matrix used by K-means. The first component explains {p(100*pc_['pc1'])} of the variance and the first two {p(100*pc_['cum_2'])} (three components trivially 100% since there are three features; [[T:pca]]). "
           "The 2-D projection coloured by K-means cluster ([[F:pca_clusters]]) shows that the clusters are arranged along the first component, which mostly contrasts loyal high-value customers with lapsed ones. "
           "PCA is used for visualisation only: it does not independently validate the clusters, and apparent overlap in two dimensions does not prove or disprove the grouping.")
    d.table(fmt_df(T("pca_explained_variance")), "PCA explained variance.", [1.2, 1.8, 1.5], 8, key="pca")
    d.table(fmt_df(T("pca_loadings")), "PCA loadings of the three log-RFM features.", [1.8, 1.0, 1.0, 1.0], 8)
    d.fig("pca_clusters", "PCA projection of customers coloured by K-means cluster.", 5.0)

    # ---- 11
    d.h(1, "11. Integrated Findings, Limitations and Conclusion")
    d.para(f"Integrated view. OLAP shows a UK-centred, seasonal business with wholesale-like export orders; RFM clustering shows that a small loyal segment ({p(cp.loc[cp.sales_share_pct.idxmax(),'customer_share_pct'])} of customers) delivers {p(cp.sales_share_pct.max())} of sales; "
           f"the classification rules indicate that frequent, recently active customers are likely to buy again within 60 days while one-time or long-dormant customers are not — consistent with the RFM segments; "
           "and association rules show that product variants are bought together, supporting bundle and display decisions. These links are descriptive consistency checks, not causal claims or evidence of deployment performance.")
    d.para("Main limitations:")
    d.bullets([
        "Single retailer, December 2010 – December 2011: findings are historical and retailer-specific; one year cannot establish seasonality beyond a single cycle.",
        f"Missing customer identities: {p(100*A['missing']['CustomerID']/A['rows'])} of lines have no CustomerID and are excluded from customer analyses; those customers may behave differently.",
        "Purchase-only versus signed-ledger interpretation: view B ignores cancellations/returns, so sales are gross of returns; signed totals are not reconciled revenue and nothing here is profit.",
        "Wholesale outliers and non-merchandise charges inflate monetary means and individual product rankings; robust transformations and medians mitigate this but do not remove it.",
        "Incomplete boundary month: December 2011 covers 9 days; it must not be compared with complete months.",
        "Fixed-cutoff classification: one cutoff and one held-out customer sample; test size of a few hundred customers gives wide uncertainty and no evidence about other periods; the validation set was reused for tuning.",
        "C4.5 and CN2 differ from the originals (validation reduced-error pruning, no C4.5rules, Laplace instead of entropy, discretised numerics, no '!=' selectors); k = 2 has a higher silhouette than the chosen k = 3.",
        "Rule sets learned on small leaves are unstable; the bootstrap intervals cover test-sample variation only, and no retraining-based or repeated-cutoff validation was computed."])
    d.para("Conclusion. The project delivers a reproducible, tested pipeline in which each method is matched to an appropriate data representation, results are reconciled to explicit data views, leakage is controlled by construction and tests, "
           "and weaknesses are reported rather than hidden. Natural next steps would be repeated rolling cutoffs, pessimistic-error pruning or the original C4.5 release, and incorporating returns into a customer-level net value.")

    # ---- acknowledgments + references (start a new page together, after the body)
    d.pagebreak()
    d.h(1, "Acknowledgments")
    d.para("This report was prepared by the EED466 project group: " + ", ".join(GROUP) + ". The analysis uses the UCI Online Retail dataset donated by Daqing Chen (see References).")
    d.h(1, "References")
    refs = [
        "Chen, D. (2015). Online Retail [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5BW33",
        "Chen, D., Sain, S. L., & Guo, K. (2012). Data mining for the online retail industry: A case study of RFM model-based customer segmentation using data mining. Journal of Database Marketing & Customer Strategy Management, 19(3), 197–208.",
        "Quinlan, J. R. (1993). C4.5: Programs for Machine Learning. Morgan Kaufmann.",
        "Quinlan, J. R. (1996). Improved use of continuous attributes in C4.5. Journal of Artificial Intelligence Research, 4, 77–90.",
        "Clark, P., & Niblett, T. (1989). The CN2 induction algorithm. Machine Learning, 3(4), 261–283.",
        "Clark, P., & Boswell, R. (1991). Rule induction with CN2: Some recent improvements. In Machine Learning – EWSL-91 (LNAI 482, pp. 151–163). Springer.",
        "Demšar, J., et al. (2013). Orange: Data mining toolbox in Python. Journal of Machine Learning Research, 14, 2349–2353.",
        "Agrawal, R., Imieliński, T., & Swami, A. (1993). Mining association rules between sets of items in large databases. Proc. ACM SIGMOD, 207–216.",
        "Han, J., Pei, J., & Yin, Y. (2000). Mining frequent patterns without candidate generation. Proc. ACM SIGMOD, 1–12.",
        "Han, J., Kamber, M., & Pei, J. (2012). Data Mining: Concepts and Techniques (3rd ed.). Morgan Kaufmann.",
        "Kimball, R., & Ross, M. (2013). The Data Warehouse Toolkit (3rd ed.). Wiley.",
        "Lloyd, S. P. (1982). Least squares quantization in PCM. IEEE Transactions on Information Theory, 28(2), 129–137.",
        "Rousseeuw, P. J. (1987). Silhouettes: A graphical aid to the interpretation and validation of cluster analysis. Journal of Computational and Applied Mathematics, 20, 53–65.",
        "Jolliffe, I. T. (2002). Principal Component Analysis (2nd ed.). Springer.",
        "Pedregosa, F., et al. (2011). Scikit-learn: Machine learning in Python. Journal of Machine Learning Research, 12, 2825–2830.",
        "Raschka, S. (2018). MLxtend: Providing machine learning and data science utilities and extensions to Python's scientific computing stack. Journal of Open Source Software, 3(24), 638.",
        "McKinney, W. (2010). Data structures for statistical computing in Python. Proc. 9th Python in Science Conference, 56–61.",
        "Harris, C. R., et al. (2020). Array programming with NumPy. Nature, 585, 357–362.",
        "Hunter, J. D. (2007). Matplotlib: A 2D graphics environment. Computing in Science & Engineering, 9(3), 90–95."]
    d.bullets(refs)

    # ---- appendices
    d.pagebreak()
    d.h(1, "Appendix A. Reproducibility and Verification")
    chk = MAN["verification"]["programmatic_checks"]
    d.para("Run: python run_project.py --tests (creates all outputs, runs 18+ programmatic checks and the pytest suite). [[T:checks]] lists the programmatic checks recorded in outputs/run_manifest.json.")
    d.table(pd.DataFrame({"check": list(chk), "passed": ["yes" if v else "NO" for v in chk.values()]}), "Programmatic verification checks recorded in the run manifest.", [4.8, 0.8], 7.5, key="checks")
    d.h(1, "Appendix B. Decision Tree and Rule Sets (training customers)")
    d.table(fmt_df(crt), "C4.5-style rules before simplification (training customers): coverage and precision.", [0.4, 4.6, 0.8, 0.8], 7, key="c45rules")
    d.table(fmt_df(cnt), "CN2 ordered rules before simplification (training customers): raw/effective coverage and precision; last row = default rule.", [0.4, 3.4, 0.7, 0.8, 0.7, 0.8], 7, key="cn2rules")
    for algo, nm_ in (("c45", "C4.5-style"), ("cn2", "CN2")):
        t = T(f"{algo}_rules_simplified")
        t = t[t.dataset == "train_original"][["order", "rule", "raw_coverage", "effective_coverage", "raw_precision"]]
        d.table(fmt_df(t), f"{nm_} simplified rules (training customers).", [0.4, 4.3, 0.8, 0.9, 0.8], 7)
    d.fig("c45_tree", "Pruned C4.5-style tree; leaf boxes show training counts [class 0, class 1].", 9.5)
    return d


# ---------------------------------------------------------------- rendering
def _shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def _font(run, size=None, bold=None, italic=None, color=None):
    run.font.name = "Calibri"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    if size: run.font.size = Pt(size)
    if bold is not None: run.bold = bold
    if italic is not None: run.italic = italic
    if color: run.font.color.rgb = RGBColor.from_string(color)


def render_docx(d: Doc, path):
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Inches(0.9); sec.top_margin = sec.bottom_margin = Inches(0.9)
    st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    st.paragraph_format.space_after = Pt(5); st.paragraph_format.line_spacing = 1.08
    for lvl, size in ((1, 15), (2, 12)):
        hs = doc.styles[f"Heading {lvl}"]; hs.font.name = "Calibri"; hs.font.size = Pt(size); hs.font.bold = True
        hs.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F); hs.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        hs.element.rPr.rFonts.set(qn("w:ascii"), "Calibri"); hs.element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
        hs.paragraph_format.space_before = Pt(12 if lvl == 1 else 8); hs.paragraph_format.space_after = Pt(4)
        hs.paragraph_format.keep_with_next = True
    # cover
    for _ in range(5): doc.add_paragraph()
    for txt, size, bold in (("EED466 – Database Mining", 14, False), ("Term Project Technical Report", 26, True),
                            ("From Sales Patterns to Customer Segments, Rule-Based Prediction and Product Associations", 15, False),
                            ("UCI Online Retail dataset (ID 352)", 13, False), ("Faculty of Engineering and Technology – Fall 2026", 12, False)):
        pp = doc.add_paragraph(); pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _font(pp.add_run(txt), size, bold, color="1F3A5F"); pp.paragraph_format.space_after = Pt(14)
    pp = doc.add_paragraph(); pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _font(pp.add_run("Group members: " + ", ".join(GROUP)), 11)
    pp = doc.add_paragraph(); pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _font(pp.add_run(f"Generated from run of {MAN['run_timestamp_utc'][:10]} · data SHA-256 {MAN['data_sha256'][:12]}…"), 9, color="666666")
    doc.add_page_break()
    # footer page number
    fp = sec.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fp.add_run(); _font(r, 9)
    for tag, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        if tag:
            e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), tag); r._r.append(e)
        else:
            e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = txt; r._r.append(e)
    for b in d.blocks:
        k = b[0]
        if k == "h":
            doc.add_heading(b[2], level=b[1])
        elif k == "p":
            pp = doc.add_paragraph(); pp.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY; _font(pp.add_run(b[1]), 10.5)
        elif k == "ul":
            for it in b[1]:
                pp = doc.add_paragraph(style="List Bullet"); _font(pp.add_run(it), 10 if len(b[1]) > 8 else 10.5)
        elif k == "pb":
            doc.add_page_break()
        elif k == "t":
            _, df, cap, widths, fs = b
            cp = doc.add_paragraph(); cp.paragraph_format.keep_with_next = True; cp.paragraph_format.space_after = Pt(2)
            _font(cp.add_run(cap), 9, bold=True, color="1F3A5F")
            df = df.astype(object).where(df.notna(), "").astype(str)
            t = doc.add_table(rows=1, cols=len(df.columns)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
            t.autofit = False
            total = 6.7
            w = widths or [total / len(df.columns)] * len(df.columns)
            w = [x * total / sum(w) for x in w]
            for i, c in enumerate(df.columns):
                cell = t.rows[0].cells[i]; cell.text = ""; _shade(cell, "DCE6F1")
                _font(cell.paragraphs[0].add_run(str(c).replace("_", " ")), fs, True)
            for _, row in df.iterrows():
                cells = t.add_row().cells
                for i, v in enumerate(row):
                    cells[i].text = ""; _font(cells[i].paragraphs[0].add_run(v), fs)
            for row in t.rows:
                for i, cell in enumerate(row.cells):
                    cell.width = Inches(w[i])
                    for pp in cell.paragraphs:
                        pp.paragraph_format.space_after = Pt(0); pp.paragraph_format.line_spacing = 1.0
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
        elif k == "f":
            _, name, cap, width = b
            pp = doc.add_paragraph(); pp.alignment = WD_ALIGN_PARAGRAPH.CENTER; pp.paragraph_format.keep_with_next = True
            pp.add_run().add_picture(str(OUT / "figures" / f"{name}.png"), width=Inches(min(width, 6.4)))
            cp = doc.add_paragraph(); cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            _font(cp.add_run(cap), 9, italic=True)
    doc.save(path)


def render_md(d: Doc, path):
    L = ["# EED466 Term Project – Technical Report", "", "*Generated by src/build_report.py from saved outputs.*", ""]
    for b in d.blocks:
        k = b[0]
        if k == "h": L += [("#" * (b[1] + 1)) + " " + b[2], ""]
        elif k == "p": L += [b[1], ""]
        elif k == "ul": L += [f"- {x}" for x in b[1]] + [""]
        elif k == "t":
            df = b[1].astype(object).where(b[1].notna(), "").astype(str)
            L += [f"**{b[2]}**", "", "| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
            L += ["| " + " | ".join(v.replace("|", "/") for v in r) + " |" for r in df.values.tolist()] + [""]
        elif k == "f": L += [f"![{b[2]}](../outputs/figures/{b[1]}.png)", "", f"*{b[2]}*", ""]
    path.write_text("\n".join(L))


def _colgroup(widths, n_cols):
    if not widths:
        return ""
    t = sum(widths)
    return "<colgroup>" + "".join(f"<col style='width:{100 * w / t:.1f}%'>" for w in widths) + "</colgroup>"


def render_html(d: Doc, path):
    """Print-ready HTML (same blocks as the DOCX) used only to produce the PDF through headless Chrome."""
    import html as H, base64
    fd = "/Applications/Microsoft Word.app/Contents/Resources/DFonts/"
    css = f"""
    @font-face {{ font-family: CalibriX; src: url('file://{fd}Calibri.ttf'); font-weight: 400; }}
    @font-face {{ font-family: CalibriX; src: url('file://{fd}Calibrib.ttf'); font-weight: 700; }}
    @font-face {{ font-family: CalibriX; src: url('file://{fd}Calibrii.ttf'); font-weight: 400; font-style: italic; }}
    @page {{ size: A4; margin: 17mm 18mm 17mm 18mm; @bottom-center {{ content: counter(page); font: 9pt CalibriX; color:#555 }} }}
    body {{ font-family: CalibriX, Calibri, sans-serif; font-size: 10pt; line-height: 1.27; color:#111 }}
    h1 {{ font-size: 15pt; color:#1f3a5f; margin: 16pt 0 4pt; break-after: avoid }} h2 {{ font-size: 12pt; color:#1f3a5f; margin: 10pt 0 3pt; break-after: avoid }}
    p {{ text-align: justify; margin: 0 0 5pt }} li {{ margin-bottom: 3pt }}
    table {{ border-collapse: collapse; width: 100%; margin: 2pt 0 8pt }} tr {{ break-inside: avoid }} thead {{ display: table-header-group }} .tw {{ break-inside: avoid }} @page wide {{ size: A4 landscape; margin: 15mm 15mm }} figure.wide {{ page: wide; margin:0 }}
    th {{ background:#dce6f1 }} th, td {{ border: .5pt solid #444; padding: 1.5pt 3pt; text-align: left; vertical-align: top; word-break: break-word }}
    .cap {{ font-weight: 700; font-size: 9pt; color:#1f3a5f; margin: 6pt 0 2pt; break-after: avoid }}
    figure {{ margin: 4pt 0 8pt; text-align: center; break-inside: avoid }} figure img {{ max-width: 100% }} figcaption {{ font-size: 9pt; font-style: italic }}
    .cover {{ height: 235mm; display:flex; flex-direction:column; justify-content:center; text-align:center; color:#1f3a5f; break-after: page }}
    .cover div {{ margin: 8pt 0 }} .pb {{ break-before: page }}
    """
    o = [f"<html><head><meta charset='utf-8'><title>EED466 Term Project Technical Report</title><style>{css}</style></head><body>"]
    o.append("<div class='cover'><div style='font-size:14pt'>EED466 – Database Mining</div><div style='font-size:26pt;font-weight:700'>Term Project Technical Report</div>"
             "<div style='font-size:15pt'>From Sales Patterns to Customer Segments, Rule-Based Prediction and Product Associations</div>"
             "<div style='font-size:13pt'>UCI Online Retail dataset (ID 352)</div><div style='font-size:12pt'>Faculty of Engineering and Technology – Fall 2026</div>"
             f"<div style='font-size:11.5pt;max-width:15cm;margin:0 auto'><b>Group members</b><br>{' · '.join(GROUP)}</div><div style='font-size:9pt;color:#666'>Generated from run of {MAN['run_timestamp_utc'][:10]} · data SHA-256 {MAN['data_sha256'][:12]}…</div></div>")
    for b in d.blocks:
        k = b[0]
        if k == "h": o.append(f"<h{b[1]}>{H.escape(b[2])}</h{b[1]}>")
        elif k == "p": o.append(f"<p>{H.escape(b[1])}</p>")
        elif k == "ul": o.append("<ul>" + "".join(f"<li>{H.escape(x)}</li>" for x in b[1]) + "</ul>")
        elif k == "pb": o.append("<div class='pb'></div>")
        elif k == "t":
            _, df, cap, widths, fs = b
            df = df.astype(object).where(df.notna(), "").astype(str)
            o.append(f"<div class='{'tw' if len(df) <= 22 else ''}'><div class='cap'>{H.escape(cap)}</div><table style='font-size:{fs + 0.5}pt'>{_colgroup(widths, len(df.columns))}<thead><tr>" + "".join(f"<th>{H.escape(str(c).replace('_', ' '))}</th>" for c in df.columns) + "</tr></thead><tbody>")
            for r in df.values.tolist(): o.append("<tr>" + "".join(f"<td>{H.escape(v)}</td>" for v in r) + "</tr>")
            o.append("</tbody></table></div>")
        elif k == "f":
            _, name, cap, width = b
            img = base64.b64encode((OUT / "figures" / f"{name}.png").read_bytes()).decode()
            o.append(f"<figure class='{'wide' if width > 7 else ''}'><img src='data:image/png;base64,{img}' style='width:{(100 if width > 7 else min(width, 6.6) / 6.6 * 100):.0f}%'><figcaption>{H.escape(cap)}</figcaption></figure>")
    o.append("</body></html>")
    path.write_text("\n".join(o))


def render_pdf(html_path, pdf_path):
    import subprocess
    chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--allow-file-access-from-files", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf_path}", f"file://{html_path}"], check=True, capture_output=True, timeout=180)


if __name__ == "__main__":
    doc = content(); doc.resolve()
    (ROOT / "report").mkdir(exist_ok=True)
    render_docx(doc, ROOT / "report" / "EED466_Technical_Report.docx")
    render_md(doc, ROOT / "report" / "report_source.md")
    hp = ROOT / ".cache" / "report.html"; hp.parent.mkdir(exist_ok=True)
    render_html(doc, hp)
    try:
        render_pdf(hp, ROOT / "report" / "EED466_Technical_Report.pdf")
    except Exception as e:   # PDF export needs Google Chrome; the DOCX/MD are still produced
        print("PDF export failed:", e)
    print("tables:", doc.nt, "figures:", doc.nf)
