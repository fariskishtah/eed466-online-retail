"""Build the 12-slide presentation + speaker notes from saved outputs.  python -m src.build_presentation"""
from __future__ import annotations
import json
import pandas as pd
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from .reporting import ROOT, load_config
GROUP = load_config().get("group_members", [])

OUT = ROOT / "outputs"
R = json.loads((OUT / "metrics" / "all_results.json").read_text())
T = lambda n: pd.read_csv(OUT / "tables" / f"{n}.csv")
NAVY = RGBColor(0x1F, 0x3A, 0x5F)
gbp = lambda x: f"£{x:,.0f}"
n = lambda x: f"{int(x):,}"


def build():
    A, V, F, K, C, AS, RF, PC = R["audit"], R["views"], R["olap_findings"], R["kmeans"], R["classification"], R["association"], R["rfm"], R["pca"]
    cmp_ = pd.DataFrame(C["comparison"]); I = C["dataset_info"]
    cp = T("cluster_profile")
    prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    notes_md = ["# Speaker notes and timing (target 9 minutes)\n"]

    def slide(title, notes, minutes):
        minutes = round(minutes * 0.77, 1)   # scale to the 8-10 minute slot
        s = prs.slides.add_slide(prs.slide_layouts[6])
        tb = s.shapes.add_textbox(Inches(0.5), Inches(0.25), Inches(12.3), Inches(0.9)).text_frame
        tb.text = title; r = tb.paragraphs[0].runs[0]; r.font.size = Pt(30); r.font.bold = True; r.font.name = "Calibri"; r.font.color.rgb = NAVY
        s.notes_slide.notes_text_frame.text = notes
        notes_md.append(f"## Slide {len(prs.slides)}: {title}  (~{minutes} min)\n\n{notes}\n")
        return s

    def bullets(s, items, x=0.5, y=1.3, w=6.2, h=5.6, size=18):
        tf = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame; tf.word_wrap = True
        for i, it in enumerate(items):
            par = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            par.text = "• " + it; par.space_after = Pt(8)
            for r in par.runs: r.font.size = Pt(size); r.font.name = "Calibri"

    def img(s, name, x, y, w):
        s.shapes.add_picture(str(OUT / "figures" / f"{name}.png"), Inches(x), Inches(y), width=Inches(w))

    def table(s, df, x, y, w, size=11, colw=None):
        rows, cols = len(df) + 1, len(df.columns)
        t = s.shapes.add_table(rows, cols, Inches(x), Inches(y), Inches(w), Inches(0.35 * rows)).table
        for j, c in enumerate(df.columns):
            t.cell(0, j).text = str(c)
        for i, row in enumerate(df.astype(str).values.tolist()):
            for j, v in enumerate(row): t.cell(i + 1, j).text = v
        for i in range(rows):
            for j in range(cols):
                for par in t.cell(i, j).text_frame.paragraphs:
                    for r in par.runs: r.font.size = Pt(size); r.font.name = "Calibri"
        if colw:
            for j, cw in enumerate(colw): t.columns[j].width = Inches(cw)

    s = slide("Online Retail: sales patterns, segments, repeat purchase, baskets",
              "Introduce the four-part narrative: understand sales patterns, identify customer segments, predict near-term repeat purchasing, find products bought together. Dataset is UCI Online Retail (ID 352), a UK online gift retailer, Dec 2010 to Dec 2011.", 0.7)
    bullets(s, [f"UCI Online Retail (ID 352): {n(A['rows'])} invoice lines, {n(A['distinct_invoices'])} invoices, {n(A['distinct_customers'])} customers, {A['distinct_countries']} countries",
                "Rows are invoice LINES, not complete orders",
                "Narrative: OLAP → RFM segments → 60-day repeat-purchase rules → product associations",
                "Methods: star-schema OLAP, K-means (+PCA), C4.5-style tree, Orange CN2, FP-Growth",
                "Reproducible: one command, config.yaml, seed 42, automated pytest suite"], w=12, h=4.6)
    gt = s.shapes.add_textbox(Inches(0.5), Inches(6.2), Inches(12.3), Inches(0.9)).text_frame; gt.word_wrap = True
    gt.text = "Group: " + ", ".join(GROUP)
    for r in gt.paragraphs[0].runs: r.font.size = Pt(16); r.font.name = "Calibri"; r.font.color.rgb = NAVY

    s = slide("Data quality and analysis views",
              f"Missing CustomerID is about a quarter of lines; those rows stay in sales analyses and baskets but are excluded from customer analyses. {n(A['exact_duplicate_rows'])} exact duplicates removed, effect quantified at about 0.23% of sales. Three views instead of one destructive cleaning rule. Revenue is LineAmount in GBP, never profit.", 1.0)
    bullets(s, [f"Missing: CustomerID {A['missing_pct']['CustomerID']:.1f}%, Description {A['missing_pct']['Description']:.2f}%",
                f"{n(A['exact_duplicate_rows'])} exact duplicates removed (0.23% of sales); {n(A['repeated_invoice_stock_pairs_after_dedup'])} repeated invoice/product pairs kept",
                f"{n(A['cancellation_lines'])} cancellation lines; {n(A['negative_qty_not_cancellation'])} other negative-quantity lines",
                "Non-merchandise codes (POST, DOT, M, AMAZONFEE …) flagged by evidence, not blindly",
                "Wholesale outliers kept; log transforms used"], w=6.3, size=17)
    table(s, T("cleaning_audit").iloc[[0, 1, 5, 6, 8]][["step", "rows_remaining_or_view_size"]].rename(columns={"rows_remaining_or_view_size": "rows"}).assign(rows=lambda d: d.rows.map(n)),
          7.0, 1.5, 5.9, 13, [4.1, 1.8])
    bullets(s, ["A ledger → B positive purchases → C identified customers"], x=7.0, y=4.5, w=5.9, size=16)

    s = slide("Preprocessing demonstrations",
              "Simple random sample without replacement, equal-frequency discretisation versus equal-width, and Min-Max versus z-score. Equal-width puts almost every customer in bin 0 because Monetary is extremely skewed. Transformed data are used only where needed: log1p plus z-score for K-means and PCA, train-fitted preprocessing for classification, binary baskets for associations.", 0.8)
    bullets(s, [f"Random sample: {n(R['sampling']['sample_rows'])} of {n(R['sampling']['population_rows'])} lines, seed 42",
                "Equal-frequency (4 bins): 25% of customers per bin; equal-width: 99.8% in bin 0",
                "Min-Max: (x−min)/(max−min); Z-score: (x−μ)/σ",
                "RFM → log1p → StandardScaler for K-means; raw GBP for OLAP; train-fitted for trees"], w=6.2, size=17)
    img(s, "discretisation_comparison", 6.9, 1.6, 6.0)

    s = slide("Star schema and OLAP operations",
              f"FactSales with degenerate InvoiceNo and four dimensions. No invented categories or cities; geography is just Country. The cube has {n(R['olap_cells']['base_cells_month_country_product'])} non-empty Month x Country x Product cells instead of a dense grid of {n(R['olap_cells']['dense_cartesian_cells'])}. Slice: Country=Germany. Dice: four countries x Q2-Q3 2011. Roll-up: month to quarter to year. Drill-down: Q4 2011 to months to days. AOV is sales over distinct invoices.", 1.2)
    img(s, "star_schema", 0.4, 1.2, 6.3)
    bullets(s, ["Hierarchy: Year → Quarter → Month → Day; Country; Product (StockCode)",
                "Slice: Country = Germany by Quarter",
                "Dice: Germany/France/EIRE/Spain × 2011Q2–Q3",
                "Roll-up: Month → Quarter → Year; drill-down: Q4 → months → days",
                "AOV = sales / distinct invoices (not additive across products)"], x=7.0, y=1.5, w=6.0, size=17)

    s = slide("Key cube findings",
              f"UK dominates. Among complete months November 2011 is the peak. December 2011 has only 9 of 31 days, so it must not be compared with complete months. Non-UK orders are much larger on average, led by the Netherlands.", 1.0)
    img(s, "olap_monthly_sales", 0.3, 1.2, 7.4)
    bullets(s, [f"UK: {F['uk_share_pct']:.1f}% of sales, {F['uk_invoice_share_pct']:.1f}% of invoices",
                f"Peak complete month {F['peak_complete_month']}: {F['peak_over_median_ratio']:.2f}× the median month; Sep–Nov = {F['sep_to_nov_2011_share_of_complete_months_pct']:.0f}% of complete-month sales",
                f"Non-UK AOV {gbp(F['non_uk_aov_gbp_pooled'])} vs UK {gbp(F['uk_aov_gbp'])}; Netherlands {gbp(F['top_non_uk_aov_gbp'])}",
                f"Top 10% of products = {F['top10pct_products_share_pct']:.0f}% of merchandise sales",
                "⚠ Dec 2011: 9 of 31 days (partial)"], x=7.8, y=1.4, w=5.3, size=16)

    s = slide("RFM and K-means segments (+ PCA extension)",
              f"RFM from identified positive purchases; reference date {RF['reference_date']}; Frequency counts distinct invoices. log1p then StandardScaler. k chosen by a rule fixed beforehand: highest silhouette among k>=3 with every cluster at least 3 percent. k=2 has a higher silhouette overall and is mentioned honestly. PCA first two components explain {100*PC['cum_2']:.0f}% of variance and is for visualisation only; it does not validate the clusters.", 1.2)
    img(s, "cluster_shares", 0.3, 1.2, 6.3)
    img(s, "pca_clusters", 6.8, 1.2, 4.2)
    bullets(s, [f"{n(RF['customers'])} customers; k = {K['k']} (silhouette {K['silhouette_final']:.2f}); k=2 scores higher but is coarser",
                f"Top-value group: {cp.customer_share_pct.max() and cp.loc[cp.sales_share_pct.idxmax(),'customer_share_pct']:.0f}% of customers, {cp.sales_share_pct.max():.0f}% of sales",
                f"PCA: 2 components = {100*PC['cum_2']:.0f}% variance (visualisation only)"], x=0.5, y=5.0, w=12.3, size=15)

    s = slide("Classification target and leakage control",
              f"Target: will an existing customer buy at least once in the next 60 days. Cutoff end of 2011-08-31. Outcome window 2011-09-01 to 2011-10-30 inclusive, half-open interval ending 2011-10-31. The data run to 2011-12-09 so the window is fully covered. {n(I['eligible_customers'])} eligible customers, one row each. Stratified 60/20/20 split, zero overlap. Preprocessing fitted on train only. The test set is used once after variants were locked. This is held-out-customer evaluation at one cutoff, not a rolling-time evaluation.", 1.0)
    bullets(s, ["Target: ≥1 positive purchase in [2011-09-01, 2011-10-31) — 60 days",
                f"Eligible: {n(I['eligible_customers'])} customers with history before the cutoff (one row each)",
                "Features: recency, frequency, monetary, AOV, tenure, #products, invoices last 90 days, is_UK — observation window only",
                "Never: CustomerID, future counts, full-period features/labels",
                "Stratified 60/20/20, seed 42, zero customer overlap; train-fitted preprocessing",
                "Tests check boundaries (23:59 vs 00:00) and that future rows change no feature"], w=12.3, size=18)

    s = slide("C4.5-style tree (not sklearn CART)",
              "sklearn DecisionTreeClassifier is CART; criterion entropy does not make it C4.5. Our compact implementation uses entropy, information gain, split information, gain ratio, the average-gain filter, numeric thresholds, minimum leaf size and validation reduced-error pruning. Differences from original C4.5 are documented: no pessimistic pruning, no nominal multiway splits, no C4.5rules.", 1.0)
    bullets(s, ["Entropy, information gain, split info, gain ratio (+ average-gain filter, release-8 numeric penalty)",
                "Numeric thresholds; min leaf tuned on validation; validation reduced-error pruning",
                f"Pruned tree: {C['c45_tree']['leaves']} leaves, depth {C['c45_tree']['depth']}; root split on {C['c45_tree']['root_feature']}",
                "Differences from Quinlan: REP not pessimistic pruning; numeric only; no C4.5rules",
                "Rules extracted root-to-leaf; coverage and precision reported"], w=5.6, size=15)
    img(s, "c45_tree", 6.0, 1.3, 7.0)

    cn = T("cn2_rules_original"); cn = cn[cn.dataset == "train_original"].head(4)
    s = slide("CN2 (Orange) ordered rules",
              "Real CN2 from Orange3: beam search, Laplace quality, significance test, minimum coverage, maximum rule length, exclusive covering, first-match prediction and an explicit default rule. Raw coverage counts the rows the rule matches alone; effective coverage counts only rows not already taken by earlier rules. Deviations: Laplace instead of entropy, discretised numerics, no not-equal selectors.", 1.2)
    p_ = C["selected_params"]["cn2_original"]
    bullets(s, [f"Beam {p_['beam_width']}, Laplace quality, min coverage {p_['min_cover']}, max length {p_['max_rule_length']}, ordered exclusive covering, explicit default rule",
                "Effective coverage respects earlier rules (checked against Orange's own learning counts)"], w=12.3, h=1.6, size=16)
    table(s, cn[["order", "rule", "raw_coverage", "effective_coverage", "effective_precision"]].assign(effective_precision=lambda d: d.effective_precision.round(3)), 0.5, 3.0, 12.3, 12, [0.6, 7.3, 1.4, 1.6, 1.4])

    cols = ["model", "variant", "accuracy", "macro_f1", "precision_pos", "recall_pos", "n_rules", "total_conditions"]
    t = cmp_[(cmp_.split == "test") & (~cmp_.variant.str.contains("sensitivity"))][cols].copy()
    for c in ["accuracy", "macro_f1", "precision_pos", "recall_pos"]: t[c] = t[c].round(3)
    t["n_rules"] = t.n_rules.apply(lambda v: "" if pd.isna(v) else int(v)); t["total_conditions"] = t.total_conditions.apply(lambda v: "" if pd.isna(v) else int(v))
    s = slide("Model comparison, simplification and class imbalance",
              f"Both models are scored on the same {C['test_n']} test customers. Majority baseline (always class 0) is 55.7 percent accuracy; both models beat it clearly (paired-bootstrap intervals exclude zero) ; No statistically significant difference was detected between C4.5-style and CN2 on this held-out test set. Simplification removed conditions while checking the whole ordered list on validation. Class 1 (purchase) is {C['class_balance']['class1_pct']:.1f} percent and class 0 is {C['class_balance']['class0_pct']:.1f} percent, so imbalance is not meaningful under the pre-set criterion (minority below 35 percent); no treatment applied. Oversampling was run as a training-only sensitivity check and was not selected on validation.", 1.4)
    table(s, t, 0.4, 1.2, 12.5, 12, [2.0, 3.2, 1.1, 1.1, 1.3, 1.1, 1.0, 1.7])
    bullets(s, [f"Same {C['test_n']} test customers; class order (0, 1) explicit; confusion matrices in report",
                f"Imbalance: class 1 = {C['class_balance']['class1_pct']:.1f}% (minority) ≥ 35% → not meaningful, no treatment; oversampling run only as sensitivity (not selected)",
                f"Simplification (validation-checked, whole list): C4.5 rules {C['simplified_summary']['c45']['total_conditions']} conditions, CN2 {C['simplified_summary']['cn2']['total_conditions']}",
                f"Both models beat the baseline (95% CI of accuracy gain: C4.5 {100*C['significance']['c45_minus_baseline']['accuracy_diff_ci95'][0]:.1f} to {100*C['significance']['c45_minus_baseline']['accuracy_diff_ci95'][1]:.1f} pts); no significant C4.5-vs-CN2 difference detected (p={C['significance']['c45_minus_cn2']['p_value_exact_mcnemar']:.2f})"], x=0.5, y=4.6, w=12.3, size=15)

    tr = T("association_top_rules").head(4)
    s = slide("Association rules: products bought together",
              f"Basket = one invoice of positive merchandise lines, repeated lines collapsed, single-item invoices kept in the denominator. {n(AS['eligible_baskets'])} baskets, {n(AS['distinct_products'])} products, FP-Growth min support 0.01, confidence 0.5, max length 3, {n(AS['rules'])} rules. Support is n(A and C)/N, confidence is n(A and C)/n(A), lift is confidence divided by the consequent's support. Metrics verified directly from counts. Association is not causation.", 1.0)
    bullets(s, [f"{n(AS['eligible_baskets'])} invoices × {n(AS['distinct_products'])} products; support ≥ 0.01 ({n(AS['min_support_baskets'])} baskets), confidence ≥ 0.5, length ≤ 3 → {n(AS['rules'])} rules"], w=12.3, h=1.0, size=16)
    table(s, tr.assign(rule=tr.antecedent.str.slice(0, 55) + " ⇒ " + tr.consequent.str.slice(0, 40))[["rule", "support", "confidence", "lift", "supporting_baskets"]].round(3),
          0.4, 2.2, 12.5, 12, [7.5, 1.1, 1.3, 1.1, 1.5])
    bullets(s, ["Pattern: colour/design variants of the same product family; useful for bundling and display",
                "Not causal; wholesale buyers buy full sets"], x=0.5, y=5.5, w=12.3, size=16)

    s = slide("Integrated findings and limitations",
              "Connect the pieces without causal claims. State the main limitations honestly: single retailer and year, missing customer IDs, purchase-only view versus signed ledger, wholesale outliers, partial December 2011, fixed-cutoff evaluation, C4.5 and CN2 differ from the originals, k=2 has the higher silhouette.", 0.8)
    bullets(s, [f"Business: UK-centred, autumn-seasonal; {cp.sales_share_pct.max():.0f}% of sales from {cp.loc[cp.sales_share_pct.idxmax(),'customer_share_pct']:.0f}% of customers",
                "Frequent, recently active customers are the likely 60-day repeat buyers; associations show variant bundles",
                "Limits: one retailer/year; 25% lines without CustomerID; gross-of-returns sales (no profit); wholesale outliers; partial Dec 2011",
                "Fixed-cutoff, ~660-customer test set; C4.5/CN2 differ from originals; k=2 has higher silhouette",
                "Descriptive and historical — no causal or deployment claims"], w=12.3, size=18)
    prs.save(ROOT / "presentation" / "EED466_Presentation.pptx")
    tot = sum(float(l.split("~")[1].split(" ")[0]) for b in notes_md for l in b.splitlines() if l.startswith("## Slide"))
    notes_md.insert(1, f"Estimated total: {tot:.1f} minutes for {len(prs.slides)} slides (8–10 min target). Split speaking time evenly across group members.\n")
    (ROOT / "presentation" / "speaker_notes.md").write_text("\n".join(notes_md))
    return len(prs.slides), tot


if __name__ == "__main__":
    (ROOT / "presentation").mkdir(exist_ok=True)
    print(build())
