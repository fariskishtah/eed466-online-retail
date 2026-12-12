# Suggested work split (3–5 students)

No names or contributions are claimed here; fill in your own. Every member must be able to explain the whole pipeline.

| Role | Main tasks | Files |
|---|---|---|
| A – Data & preprocessing | download/verify data, quality audit, views, sampling, discretisation, normalisation | `src/data_loading.py`, `src/preprocessing.py`, report §2–3 |
| B – OLAP | star schema, cube operations, findings, figures | `src/olap.py`, report §4 |
| C – Customers & clustering | RFM, distances, K-means, PCA | `src/customer_features.py`, `src/clustering.py`, report §5, §10 |
| D – Rule-based classification | target/leakage, C4.5-style tree, CN2, evaluation, simplification, imbalance | `src/classification_dataset.py`, `src/c45.py`, `src/cn2_model.py`, `src/experiment.py`, `src/rule_simplification.py`, report §6–8 |
| E – Associations & integration | baskets, FP-Growth, report/slides assembly, tests | `src/association.py`, `tests/`, report §9, §11, slides |

With 3 students: merge A+B, C+E, keep D. With 4: merge B into A or E. Rehearse the 8–10 minute talk with equal speaking time (see `presentation/speaker_notes.md`).
