# Requirements traceability

Rubric weights: preprocessing 15%, OLAP 20%, similarity/clustering 15%, C4.5+CN2+rule optimisation 30%, association+imbalance 10%, integration/report/presentation 10%.

| Requirement (PDF section) | Implementation | Output artifact | Report section | Verification |
|---|---|---|---|---|
| 3.1 Describe dataset, types | src/data_loading.py; notebook §1 | tables/data_dictionary.csv, column_types.csv, quality_audit.json | §2.1 | row count/shape check vs 541,909; tests/test_data_integrity.py |
| 3.1 Missing, duplicates, inconsistent values, outliers | data_loading.quality_audit, outlier_table | tables/missing_values.csv, nonmerch_codes.csv, outlier_summary.csv, outlier_reversals.csv | §2.2 | audit counts recomputed in tests |
| 3.1 Simple random sampling | preprocessing.simple_random_sample | tables/sampling_comparison.csv | §3 | seed 42, replace=False |
| 3.1 Discretisation (equal-frequency) | preprocessing.discretisation_demo | tables/discretisation_monetary.csv; figures/discretisation_comparison.png | §3 | bin counts sum to customers; ties handled by np.unique |
| 3.1 Min-Max and Z-score | preprocessing.minmax/zscore | tables/normalisation_demo.csv, transformation_mapping.csv | §3 | formulas shown; mapping table |
| 3.2 Cube ≥3 dimensions, measures, hierarchies | src/olap.py | tables/olap_*.csv; figures/star_schema.png | §4 | totals reconcile to view B (run_project.verify) |
| 3.2 Slice/Dice/Roll-up/Drill-down | olap.olap_examples | tables/olap_slice/dice/rollup_*/drill_*.csv | §4 | non-empty examples chosen after inspection |
| 3.2 ≥3 findings | olap.olap_findings | metrics/olap_findings.json; figures/olap_*.png | §4.1 | numbers read from JSON |
| 3.3 Representation, Euclid + 2nd distance, K-means, k justification, cluster meaning | customer_features.py, clustering.py | tables/distance_demo.csv, kmeans_sweep.csv, cluster_profile.csv | §5 | no full distance matrix; silhouette on all customers |
| 3.4 Target + evaluation strategy | classification_dataset.py | processed/classification_dataset.csv | §6.1–6.2 | tests/test_leakage.py |
| 3.4 C4.5 + rules | c45.py | rules/c45_tree.txt, c45_rules.txt; figures/c45_tree.png | §6.3 | tests/test_algorithms.py (Quinlan example, rules==tree) |
| 3.4 CN2 + rules + default | cn2_model.py (Orange) | rules/cn2_rules.txt; tables/cn2_rules_original.csv | §7 | Orange-vs-first-match equality; covering counts |
| 3.4 Accuracy, confusion matrix, P/R/F1 | evaluation.py, experiment.py | tables/model_comparison.csv; figures/confusion_matrices_test.png | §7.1 | confusion totals = test size |
| 3.4 Simplify rules of both methods | rule_simplification.py | tables/rule_simplification_log.csv; rules/*_simplified.txt | §7.2 | criterion fixed before test |
| 3.5 Class imbalance | experiment.py | tables/class_distribution_by_split.csv; tuning_grid_validation.csv | §8 | oversampling affects train only (verify) |
| 3.6 Association analysis | association.py | tables/association_*.csv | §9 | metrics re-computed from counts; tests/test_association_metrics.py |
| 4 Optional extension: PCA (one) | clustering.pca_extension | tables/pca_*.csv; figures/pca_clusters.png | §10 | explained variance printed |
| 5 Deliverables: report, code, data, presentation | report/, notebooks/, data/processed, presentation/ | see README | — | files exist (verify: all_registered_outputs_exist) |
| 8 Parameters, seeds, split, libraries, citations | config.yaml; outputs/run_manifest.json | manifest | §2.4, References | manifest lists versions and seeds |
