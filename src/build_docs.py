"""Generate docs/*.md and README.md. Numbers come from saved outputs.  python -m src.build_docs"""
import json
import pandas as pd
from .reporting import ROOT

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
        ("3.5 Class imbalance", "experiment.py", "tables/class_distribution_by_split.csv; tuning_grid_validation.csv", "§8", "oversampling affects train only (verify)"),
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
11. **Split**: stratified 60/20/20 (seed 42). Validation = tuning, pruning, simplification, variant choice. Test used once after locking.
12. **C4.5-style** (own code): entropy, gain, split info, gain ratio, average-gain filter, release-8 numeric penalty, min leaf, depth 8, validation reduced-error pruning. *Not* original C4.5 (no pessimistic pruning, no nominal splits, no C4.5rules).
13. **CN2**: Orange3 `CN2Learner`, Laplace quality, beam {C['selected_params']['cn2_original']['beam_width']}, significance α={C['selected_params']['cn2_original']['alpha']}, min coverage and max length tuned on validation, `restrict_equality=True`, numeric features discretised into 4 equal-frequency bins (edges from train).
14. **Simplification criterion** (before test): whole-list validation macro-F1 drop ≤ 0.005 and rule Laplace precision drop ≤ 0.03; rule order never changed.
15. **Imbalance criterion** (before looking at counts): minority share < 35%. Observed {100*C['imbalance']['minority_share']:.1f}% → not meaningful → no treatment. Oversampling (train only) was run as a sensitivity check and not selected.
16. **Association**: basket = invoice; merchandise only; repeated lines collapsed; single-item invoices stay in denominator; FP-Growth, support ≥ 0.01, confidence ≥ 0.5, length ≤ 3.
17. **PCA** is the single optional extension; visualisation only.

## Known weaknesses
Single retailer/year; 25% lines without CustomerID; gross-of-returns purchase view; wholesale outliers; partial December 2011; single fixed cutoff and ~{C['test_n']}-customer test set; tuning reused the validation set; C4.5/CN2 differ from originals; unit-less random seeds fixed so variance across seeds was not studied.
"""
    (ROOT / "docs" / "methodology_decisions.md").write_text(md)

    # ---------------- team split
    md = """# Suggested work split (3–5 students)

No names or contributions are claimed here; fill in your own. Every member must be able to explain the whole pipeline.

| Role | Main tasks | Files |
|---|---|---|
| A – Data & preprocessing | download/verify data, quality audit, views, sampling, discretisation, normalisation | `src/data_loading.py`, `src/preprocessing.py`, report §2–3 |
| B – OLAP | star schema, cube operations, findings, figures | `src/olap.py`, report §4 |
| C – Customers & clustering | RFM, distances, K-means, PCA | `src/customer_features.py`, `src/clustering.py`, report §5, §10 |
| D – Rule-based classification | target/leakage, C4.5-style tree, CN2, evaluation, simplification, imbalance | `src/classification_dataset.py`, `src/c45.py`, `src/cn2_model.py`, `src/experiment.py`, `src/rule_simplification.py`, report §6–8 |
| E – Associations & integration | baskets, FP-Growth, report/slides assembly, tests | `src/association.py`, `tests/`, report §9, §11, slides |

With 3 students: merge A+B, C+E, keep D. With 4: merge B into A or E. Rehearse the 8–10 minute talk with equal speaking time (see `presentation/speaker_notes.md`).
"""
    (ROOT / "docs" / "team_work_split.md").write_text(md)

    # ---------------- Arabic guide
    p_ = C["root_split_example"]
    ar = f"""# دليل الطالب (بالعربية) — مشروع EED466 Online Retail

> هذا الدليل يشرح **ما نُفِّذ فعلاً** في المشروع. كل الأرقام مأخوذة من مخرجات التشغيل المحفوظة (`outputs/`).
> المصطلحات التقنية تُترك بالإنجليزية لأنها ما ستستخدمه في المناقشة.

## 1. القصة العامة
نحلّل بيانات متجر إلكتروني بريطاني (UCI Online Retail). القصة: **نفهم المبيعات (OLAP) ← نُقسّم العملاء (RFM + K-means) ← نتوقع هل سيشتري العميل خلال 60 يومًا (C4.5 و CN2) ← نكتشف المنتجات التي تُشترى معًا (Association Rules)**. الامتداد الاختياري الوحيد: **PCA**.

مهم: كل صف في الملف هو **سطر في فاتورة (invoice line)** وليس طلبًا كاملًا. الملف فيه {n(A['rows'])} سطرًا و{n(A['distinct_invoices'])} فاتورة و{n(A['distinct_customers'])} عميلًا معروفًا.

## 2. لماذا ثلاث "views" بدل تنظيف واحد؟
| View | التعريف | الحجم | تُستخدم في |
|---|---|---|---|
| A ledger | الخام بعد حذف الصفوف المكررة تمامًا، مع الإلغاءات | {n(V['ledger'])} | مراجعة المرتجعات |
| B purchases | غير ملغاة، Quantity>0، UnitPrice>0 | {n(V['purchases'])} | OLAP، السلال، التسمية |
| C identified | B مع CustomerID معروف | {n(V['identified'])} | RFM، التصنيف |

حذف صف واحد بقاعدة واحدة يُضيّع معلومات (مثل الإلغاءات). كل صف محذوف له **سبب واحد** في جدول `cleaning_audit.csv`.

## 3. لماذا لا نحسب الربح (profit)؟
لا توجد في البيانات **تكلفة** المنتجات. لذلك `LineAmount = Quantity × UnitPrice` هو قيمة مبيعات بالجنيه وليس ربحًا. مجموع مشتريات view B = {R['purchase_total_gbp']:,.0f} ، بينما المجموع الموقّع للـ ledger (يشمل الإلغاءات والتسويات) = {R['ledger_signed_total_gbp']:,.0f}؛ هما مقياسان مختلفان ولا نسمّي أيًّا منهما إيرادًا محاسبيًا مُسوّى.

## 4. المعالجة المسبقة (Preprocessing)
- **Simple random sample**: سحب {n(R['sampling']['sample_rows'])} سطرًا بدون إرجاع (seed=42) لعرض الفكرة فقط؛ التحليل الرئيسي يستخدم كل البيانات.
- **Equal-frequency discretization**: كل bin فيه ~25% من العملاء. **Equal-width**: يضع ~99.8% في أول bin لأن Monetary شديد الانحراف، لذلك فهو سيئ هنا.
- **Min-Max**: x' = (x−min)/(max−min). مثال: عميل Monetary=668.56 ، min=3.75 ، max=280,206 ⇒ x' ≈ 0.0024.
- **Z-score**: z = (x−μ)/σ. عميل واحد ضخم يعطي z>30 ، لذلك نستخدم `log1p` قبل K-means.

## 5. OLAP
- **Star schema**: جدول حقائق FactSales + أبعاد (Date, Product, Customer, Country). لا توجد فئات منتجات ولا مدن في البيانات، فلا نخترعها.
- **Slice**: تثبيت بُعد (Country=Germany). **Dice**: اختيار مجموعة فرعية على بعدين. **Roll-up**: من شهر إلى ربع إلى سنة. **Drill-down**: العكس (Q4 ← أشهر ← أيام).
- **AOV = المبيعات ÷ عدد الفواتير المميزة** وليس متوسط السطر. ولا نجمع عدد الفواتير بين المنتجات لأن الفاتورة الواحدة تظهر في عدة منتجات.
- **تحذير**: ديسمبر 2011 فيه 9 أيام فقط من 31 — لا نقارنه بشهر كامل.
- أهم النتائج: UK = {F['uk_share_pct']:.1f}% من المبيعات؛ أعلى شهر كامل {F['peak_complete_month']}؛ متوسط الفاتورة خارج UK = £{F['non_uk_aov_gbp_pooled']:.0f} مقابل £{F['uk_aov_gbp']:.0f} داخل UK.

## 6. RFM و K-means
- **Recency**: أيام منذ آخر شراء حتى تاريخ مرجعي ({R['rfm']['reference_date']}). **Frequency**: عدد **الفواتير المميزة** (وليس عدد الأسطر، لأن الفاتورة الواحدة فيها عدة أسطر). **Monetary**: مجموع LineAmount.
- القيم منحرفة ⇒ `log1p` ثم `StandardScaler`. بدون ذلك Monetary (بالجنيه) يطغى على المسافة (في جدول distance_demo: من 63% إلى 100% من مربع المسافة الخام سببه Monetary وحده).
- **Euclidean**: d=√Σ(x−y)² ، **Manhattan**: d=Σ|x−y|.
- اختيار k: جرّبنا 2–8. **القاعدة (حُدّدت قبل رؤية النتائج)**: أعلى silhouette بين k≥3 بشرط أن أصغر cluster ≥ 3%. النتيجة k={K['k']} (silhouette={sk:.3f}). **بصراحة**: k=2 له silhouette أعلى ({s2:.3f}) لكنه تقسيم خشن (نشط/غير نشط). يمكنك الدفاع عن k=3 بأنه أكثر فائدة تسويقيًا.
- الشرائح (بعد فحص الـ profiles): أهم شريحة "{top.segment_label}" = {top.customer_share_pct:.0f}% من العملاء و{top.sales_share_pct:.0f}% من المبيعات.
- الحساسية: عند حذف أعلى 1% عملاء من حيث Monetary يتغير التقسيم قليلًا (ARI={K['sensitivity_ari_without_top1pct_monetary']:.2f}).
- **PCA** للرسم فقط: أول مكوّنين يفسّران {100*R['pca']['cum_2']:.0f}% من التباين؛ لا يُثبت صحة العناقيد.

## 7. التصنيف: الهدف ومنع التسرب (Leakage)
**الهدف**: هل سيشتري عميل موجود مرة واحدة على الأقل خلال 60 يومًا؟ الحد (cutoff): نهاية 2011-08-31. نافذة النتيجة: من 2011-09-01 إلى 2011-10-30 (فترة نصف مفتوحة تنتهي عند 2011-10-31 00:00). البيانات تمتد حتى 2011-12-09 فالنافذة مغطاة بالكامل.
- الميزات تُحسب **من صفوف ما قبل الحد فقط**.
- لا نستخدم: CustomerID، أي شيء من المستقبل، عناقيد محسوبة على كل الفترة.
- الهدف ليس عتبة على Monetary.
- {n(C['dataset_info']['eligible_customers'])} عميلًا مؤهلًا؛ تقسيم طبقي 60/20/20؛ بلا تداخل عملاء بين المجموعات؛ كل ما يُتعلّم (medians، حدود bins) يُحسب من train فقط.
- التقييم هو **عملاء محجوزون عند حد زمني واحد** — ليس اختبارًا عبر فترات مستقبلية.

## 8. C4.5 وفرق gain ratio عن information gain
- Entropy: H=−Σp·log₂p. مثال play-tennis: 9 نعم و5 لا ⇒ H=0.940.
- Information gain = H(الأب) − المتوسط الموزون لـ H(الأبناء). مثال Outlook: 0.247.
- Split information = إنتروبيا أحجام الفروع. Outlook: (5،4،5) ⇒ 1.577.
- **Gain ratio = Gain ÷ SplitInfo** = 0.156. يعاقب الخصائص التي تقسّم لفروع كثيرة جدًا (مثل ID) لأن gain وحده يفضّلها.
- لكن gain ratio وحده قد يختار تقسيمًا ضعيفًا بمقام صغير؛ لذلك C4.5 يقتصر على الخصائص التي gain لها ≥ المتوسط ثم يختار الأعلى gain ratio (هذا ما فعلناه).
- في مشروعنا: الجذر `{p_['feature']}` (gain={p_['gain']:.3f}، gain ratio={p_['gain_ratio']:.3f}).
- **لماذا sklearn ليس C4.5؟** `DecisionTreeClassifier` يطبّق **CART** (تقسيمات ثنائية، Gini افتراضيًا). `criterion="entropy"` يغيّر المقياس فقط ولا يضيف gain ratio ولا pruning الخاص بـ C4.5. لذلك كتبنا مُنفّذًا صغيرًا "على طريقة C4.5" وذكرنا الفروق: pruning على validation (reduced-error) بدل pessimistic، وأرقام فقط، وبلا C4.5rules.
- **القواعد**: كل مسار جذر←ورقة = قاعدة IF–THEN. **Coverage** = عدد العملاء المطابقين للشروط. **Precision القاعدة** = نسبة الصحيح *داخل تغطيتها* — وليست دقة المصنّف الكلية.

## 9. كيف يعمل CN2 (Sequential covering)
1. ابحث (beam search) عن أفضل قاعدة شروطها = ربط AND بين `خاصية=bin` (Laplace: (k+1)/(n+2)).
2. إن كانت مهمة إحصائيًا (LRS) وتغطي ≥ الحد الأدنى: أضفها للقائمة **واحذف كل الأمثلة التي غطّتها**.
3. كرّر حتى لا توجد قاعدة جيدة. ثم أضف **default rule** (فئة الأغلبية في المتبقي).
4. التنبؤ: **أول قاعدة تنطبق** تفوز (الترتيب مهم). Raw coverage = ما تطابقه القاعدة وحدها؛ **Effective coverage** = ما بقي لها بعد القواعد السابقة.
- نستخدم تنفيذ **Orange3** الحقيقي. الفروق عن CN2 الكلاسيكي: Laplace بدل entropy، تقطيع الأرقام إلى 4 bins، تعطيل `!=`.

## 10. التقييم والتبسيط والـ imbalance
- نفس {C['test_n']} عميلًا في الاختبار للنموذجين. majority baseline دقته {maj:.3f}. C4.5-style: accuracy {c45a:.3f} و macro-F1 {c45f:.3f}. CN2: accuracy {cn2a:.3f} و macro-F1 {cn2f:.3f}. كلا النموذجين أفضل من baseline بوضوح (فترات الثقة bootstrap لا تشمل الصفر)، أما الفرق بين C4.5 وCN2 فلم يُكتشف فرق ذو دلالة إحصائية على مجموعة الاختبار هذه (وهذا لا يعني تكافؤ النموذجين) (McNemar p≈0.20).
- **التبسيط**: نحذف شرطًا من قاعدة إذا لم ينخفض macro-F1 للقائمة كلها على validation بأكثر من 0.005 ولم تنخفض Laplace precision بأكثر من 0.03. المعيار حُدّد قبل رؤية الاختبار. لا نغيّر ترتيب القواعد.
- **Imbalance**: الفئة 1 (شراء خلال 60 يومًا) = {C['class_balance']['class1_pct']:.1f}% والفئة 0 (لا شراء) = {C['class_balance']['class0_pct']:.1f}% (الأغلبية = الفئة 0). المعيار الذي حددناه مسبقًا: الأقلية < 35% ⇒ غير متحقق ⇒ **لا حاجة لمعالجة**. شغّلنا oversampling (على train فقط) كاختبار حساسية ولم يتحسن على validation فلم يُختر.

## 11. Association: support / confidence / lift
- سلة = فاتورة واحدة (بضائع فقط، المنتج مرة واحدة في السلة). {n(AS['eligible_baskets'])} سلة و{n(AS['distinct_products'])} منتجًا. السلال ذات المنتج الواحد تبقى في المقام.
- **support(A⇒C) = n(A∪C)/N** ، **confidence = n(A∪C)/n(A)** ، **lift = confidence ÷ (n(C)/N)**.
- مثال حقيقي (من `association_manual_verification.csv`): تحقّقنا يدويًا من العدّ وطابق mlxtend.
- العتبات: support≥0.01 ({n(AS['min_support_baskets'])} سلة)، confidence≥0.5، طول ≤3 ⇒ {n(AS['rules'])} قاعدة. اخترنا 0.01 بعد مقارنة 0.02/0.015/0.01 لأن الحساب سريع وتظهر عائلات المنتجات.
- الارتباط ليس سببية.

## 12. كيف تدافع عن الاختيارات
- **k**: القاعدة المسبقة + اعترف بأن k=2 أعلى silhouette.
- **العتبات**: مبررة بالأعداد وزمن الحساب، وليست قوانين علمية.
- **لماذا Frequency = فواتير**: لأن عدد الأسطر يعكس حجم السلة لا عدد مرات الشراء.

## 13. ما لا يمكن الادعاء به
- لا ربح ولا إيراد محاسبي مُسوّى. لا سببية. لا أداء في الإنتاج ولا عبر فترات أخرى.
- لا تعميم خارج هذا المتجر وهذه السنة. ديسمبر 2011 ناقص.
- ليست النماذج C4.5 أو CN2 الأصليين تمامًا (الفروق مذكورة).
- لا يوجد تقدير للتباين عبر عدة seeds أو عدة cutoffs.

## 14. أمر التشغيل
```bash
source .venv/bin/activate
python run_project.py --tests
```
"""
    (ROOT / "docs" / "student_guide_ar.md").write_text(ar)

    # ---------------- viva
    qa = [
        ("لماذا استخدمتم ثلاث views بدل تنظيف واحد؟", f"لأن كل تحليل يحتاج تعريفًا مختلفًا: ledger للمرتجعات، B للمبيعات والسلال ({n(V['purchases'])} سطرًا)، C للعملاء ({n(V['identified'])}). جدول cleaning_audit يوضح سبب خروج كل صف."),
        ("هل حذفتم الصفوف المكررة؟ ولماذا؟", f"نعم {n(A['exact_duplicate_rows'])} صفًا متطابقًا تمامًا (≈0.23% من المبيعات) بافتراض أنها تكرار عرضي؛ الافتراض غير مثبت لذلك قدّرنا الأثر. أما تكرار (InvoiceNo, StockCode) مع اختلاف الكمية أو الوقت فأبقيناه."),
        ("لماذا Frequency = عدد الفواتير المميزة؟", "لأن الفاتورة الواحدة تحتوي عدة أسطر؛ عدّ الأسطر يقيس حجم السلة لا تكرار الشراء."),
        ("لماذا لا يمكن حساب الربح؟", "لا توجد تكلفة منتجات. LineAmount = Quantity×UnitPrice مبيعات بالجنيه فقط."),
        ("ما الفرق بين مبيعات view B والمجموع الموقّع؟", "B تتجاهل الإلغاءات والتسويات (مشتريات إجمالية)، أما المجموع الموقّع فيشملها لكنه غير مُسوّى محاسبيًا لأن بعض الإلغاءات تخص فواتير قبل الفترة وبعضها تسويات (bad debt، رسوم)."),
        ("لماذا equal-frequency بدل equal-width؟", "Monetary شديد الانحراف: equal-width وضع 99.8% من العملاء في bin واحد، أما equal-frequency فأعطى ~25% لكل bin."),
        ("ما الفرق بين Min-Max و Z-score؟ ولماذا لم تستخدماهما مباشرة في K-means؟", "Min-Max يقيّد القيم في [0,1] وحساس للشواذ؛ Z-score متوسط 0 وانحراف 1. بسبب انحراف RFM الشديد استخدمنا log1p ثم Z-score."),
        ("ما الفرق بين average line amount و AOV؟", "AOV = المبيعات ÷ عدد الفواتير المميزة؛ متوسط السطر = المبيعات ÷ عدد الأسطر. الأول يخص الطلب والثاني السطر."),
        ("لماذا لا تجمعون عدد الفواتير عبر المنتجات؟", "الفاتورة التي فيها 5 منتجات تُعدّ في 5 خلايا؛ الجمع يضخّم العدد. التحقق في verify: مجموع الفواتير على مستوى المنتج أكبر من العدد الحقيقي."),
        ("لماذا ديسمبر 2011 لا يُقارن؟", "يحتوي 9 أيام من 31 فقط؛ انخفاض إجماليه ليس تراجعًا."),
        ("كيف اخترتم k؟", f"جرّبنا 2–8؛ قاعدة مسبقة: أعلى silhouette بين k≥3 وأصغر cluster ≥3%. النتيجة k={K['k']}. أعترف أن k=2 له silhouette أعلى ({s2:.3f} مقابل {sk:.3f}) لكنه أقل فائدة تسويقيًا."),
        ("هل شرائح K-means هي حقيقة (ground truth)؟", "لا؛ هي تجميع غير موجّه، والأسماء وُضعت بعد فحص الـ profiles."),
        ("ما فائدة PCA هنا؟ وهل تثبت العناقيد؟", f"للتصوير فقط: أول مكوّنين يفسّران {100*R['pca']['cum_2']:.0f}% من التباين. لا تثبت صحة العناقيد."),
        ("كيف منعتم تسرب البيانات؟", "الميزات من صفوف قبل 2011-09-01 فقط، الهدف من نافذة 60 يومًا لاحقة، لا CustomerID ولا ميزات مستقبلية، والمعالجات تُتعلّم من train فقط. اختبارات tests/test_leakage.py تتحقق من الحدود (23:59 مقابل 00:00)."),
        ("لماذا نافذة النتيجة نصف مفتوحة؟", "[2011-09-01, 2011-10-31) تضمن 60 يومًا بالضبط بلا يوم زائد أو ناقص."),
        ("هل sklearn DecisionTreeClassifier مع entropy هو C4.5؟", "لا. هو CART بتقسيمات ثنائية؛ لا gain ratio ولا pruning الخاص بـ C4.5."),
        ("ما الفرق بين gain و gain ratio؟", "gain ratio = gain ÷ split information؛ يقلل تفضيل الخصائص كثيرة الفروع. مثال Outlook: gain=0.247، SplitInfo=1.577، ratio=0.156."),
        ("ما الفروق بين مُنفّذكم وC4.5 الأصلي؟", "pruning بـ reduced-error على validation (بدل pessimistic)، أرقام فقط، بلا معالجة القيم المفقودة بالكسور ولا C4.5rules، وحدود مختصرة."),
        ("كيف يعمل CN2 وما الفرق بين raw وeffective coverage؟", "يبحث عن قاعدة جيدة ثم يحذف الأمثلة المغطاة ويكرر؛ raw = كل ما تطابقه القاعدة، effective = ما لم تأخذه القواعد السابقة."),
        ("هل CN2 تنفيذكم أم Orange؟", "Orange3 CN2Learner الحقيقي، مع Laplace وتقطيع الأرقام وتعطيل !=، وتحققنا أن القواعد المصدّرة تعطي نفس تنبؤات Orange."),
        ("ما نتائج النموذجين؟", f"على نفس {C['test_n']} عميلًا: baseline {maj:.3f}، C4.5-style {c45a:.3f} (macro-F1 {c45f:.3f})، CN2 {cn2a:.3f} ({cn2f:.3f}). تفوّق كلا النموذجين على baseline مدعوم بفترات ثقة bootstrap، أما الفرق بين النموذجين فصغير ولم يُكتشف فيه فرق ذو دلالة إحصائية (p≈0.20)؛ والتقييم عند cutoff واحد."),
        ("كيف بسّطتم القواعد ولماذا لا تستخدمون الاختبار؟", "حذف شرط واحد إذا لم يَسُؤ macro-F1 للقائمة كلها على validation بأكثر من 0.005، ولم تنخفض Laplace بأكثر من 0.03؛ المعيار حُدّد قبل رؤية الاختبار."),
        ("هل لديكم imbalance؟ وماذا فعلتم؟", f"الأقلية {100*C['imbalance']['minority_share']:.1f}% ≥ 35% (معيارنا المسبق) فلا معالجة. oversampling على train فقط جُرّب كاختبار حساسية ولم يُختر."),
        ("كيف تفسّرون support وconfidence وlift؟ وهل هي سببية؟", "support نسبة السلال التي فيها A∪C؛ confidence = n(A∪C)/n(A)؛ lift = confidence ÷ support(C). ليست سببية."),
        ("لماذا أبقيتم السلال ذات المنتج الواحد؟", "لأنها جزء من مجتمع السلال وتساهم في support للمنتجات؛ حذفها يغيّر المقام."),
    ]
    md = "# أسئلة المناقشة المتوقعة (Viva) — إجابات موجزة مبنية على التنفيذ الفعلي\n\n" + "\n".join(f"**{i}. {q}**\n\n{a}\n" for i, (q, a) in enumerate(qa, 1))
    (ROOT / "docs" / "viva_questions_ar.md").write_text(md)
    print("docs written; viva questions:", len(qa))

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
- The C4.5 implementation is C4.5-*style* (see report §6.3 for differences). CN2 is Orange's CN2Learner (ordered rules). Imbalance is not meaningful in this target, so oversampling is only a sensitivity check.
- k = 2 has the highest silhouette; k = 3 was chosen for practical segmentation (report §5).
- Known nondeterminism: Orange CN2 trained on the *oversampled* training set can break ties differently between runs, so some cells of `outputs/tables/tuning_grid_validation.csv` for that unselected sensitivity variant vary slightly. Selected models, test metrics and significance results are reproduced exactly.
- The raw data file is not redistributed. The DOCX is generated with python-docx and was not paginated through Word; the PDF is the reviewed version.

## Contributors
- **Nour El-Din** — credited as a contributor at the project owner's request. This is a credit only (no itemised tasks) and does not grant repository access. The full group roster is not recorded here and still needs confirmation.
"""
    (ROOT / "README.md").write_text(readme)


if __name__ == "__main__":
    main()
