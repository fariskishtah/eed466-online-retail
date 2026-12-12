# Methodology decisions (and why)

1. **Dataset**: original *Online Retail.xlsx* (UCI 352), not *Online Retail II*. File SHA-256 `43465a06f2ccf7c8b5bd2892bc7defb52f97487934fe93b16ae4c3936424676d`. 541,909 rows (matches the advertised count).
2. **Views** instead of one cleaning rule: A ledger (536,641 rows), B positive purchases (524,878), C identified purchases (392,692).
3. **Exact duplicates removed** (5,268 rows, ≈0.23% of sales). Assumption: identical rows are accidental repeats; unprovable, so quantified. Repeated InvoiceNo/StockCode pairs are *kept* (legitimate separate lines).
4. **Non-merchandise** = explicit evidence-based list (POST, DOT, M, C2, D, S, BANK CHARGES, AMAZONFEE, CRUK, B, ADJUST…, gift_* vouchers). Alphanumeric merchandise codes are kept. Excluded only from product analyses/baskets; they remain in view B totals.
5. **Descriptions**: most frequent observed description per StockCode (valid sales lines preferred, ties alphabetical); no names invented.
6. **Revenue**: LineAmount = Quantity × UnitPrice (GBP). Not profit (no costs); signed ledger total is not reconciled accounting revenue.
7. **OLAP**: pandas group-bys; distinct invoices per cell; AOV = sales/distinct invoices; December 2011 flagged partial.
8. **RFM**: reference date 2011-12-10 (day after last purchase). Frequency = distinct invoices. log1p + StandardScaler for K-means.
9. **k selection rule** (fixed beforehand): highest silhouette among k ≥ 3 with every cluster ≥ 3%. Chosen k = 3 (silhouette 0.337); k = 2 has 0.433 and is acknowledged as a coarser alternative.
10. **Target**: ≥1 positive purchase in [2011-09-01, 2011-10-31) (60 days); cutoff end of 2011-08-31; eligible = customers with history. Features strictly before the cutoff.
11. **Split**: stratified 60/20/20 (seed 42). Validation = tuning, pruning, simplification, variant choice. Test used once after locking.
12. **C4.5-style** (own code): entropy, gain, split info, gain ratio, average-gain filter, release-8 numeric penalty, min leaf, depth 8, validation reduced-error pruning. *Not* original C4.5 (no pessimistic pruning, no nominal splits, no C4.5rules).
13. **CN2**: Orange3 `CN2Learner`, Laplace quality, beam 5, significance α=0.05, min coverage and max length tuned on validation, `restrict_equality=True`, numeric features discretised into 4 equal-frequency bins (edges from train).
14. **Simplification criterion** (before test): whole-list validation macro-F1 drop ≤ 0.005 and rule Laplace precision drop ≤ 0.03; rule order never changed.
15. **Imbalance criterion** (before looking at counts): minority share < 35%. Observed 44.3% → not meaningful → no treatment. Oversampling (train only) was run as a sensitivity check and not selected.
16. **Association**: basket = invoice; merchandise only; repeated lines collapsed; single-item invoices stay in denominator; FP-Growth, support ≥ 0.01, confidence ≥ 0.5, length ≤ 3.
17. **PCA** is the single optional extension; visualisation only.

## Known weaknesses
Single retailer/year; 25% lines without CustomerID; gross-of-returns purchase view; wholesale outliers; partial December 2011; single fixed cutoff and ~664-customer test set; tuning reused the validation set; C4.5/CN2 differ from originals; unit-less random seeds fixed so variance across seeds was not studied.
