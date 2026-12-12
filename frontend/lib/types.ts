/** Data contract for frontend/public/data/*.json (written by `python -m src.export_dashboard`). */
export type Row = Record<string, string | number | boolean | null>;

export interface Kpi { id: string; label: string; value: number; unit: "gbp" | "count" | "pct"; definition: string }
export interface MonthPoint { month: string; sales_gbp: number; invoices: number; aov_gbp: number; complete: boolean; days_covered: number; days_in_month: number }
export interface CountryPoint { country: string; sales_gbp: number; share_pct: number; invoices: number; aov_gbp: number }
export interface Overview {
  kpis: Kpi[]; monthly: MonthPoint[]; countries: CountryPoint[]; findings: { title: string; text: string }[];
  objective: string; scope: { dataset: string; period: string; granularity: string; historical: string }; limitations: string[];
}

export interface MissingRow { column: string; missing: number; missing_pct: number }
export interface FlowStep { step: string; rows_remaining_or_view_size: number; rows_removed_at_step: number; reason: string | null }
export interface Quality {
  raw: { rows: number; columns: number; date_min: string; date_max: string; invoices: number; stock_codes: number; customers: number; countries: number };
  missing: MissingRow[];
  audit: {
    exact_duplicate_rows: number; cancellation_lines: number; cancellation_invoices: number; quantity_neg_zero_pos: [number, number, number];
    unitprice_neg_zero_pos: [number, number, number]; negative_qty_not_cancellation: number; repeated_invoice_stock_pairs_after_dedup: number;
    rows_in_repeated_pairs_after_dedup: number; stockcodes_with_multiple_descriptions: number;
    stockcodes_with_multiple_descriptions_after_case_space_normalisation: number; nonmerch_lines: number; lines_per_invoice_median: number;
  };
  duplicate_effect: { duplicate_rows: number; duplicate_rows_in_positive_view: number; positive_sales_before_dedup: number; positive_sales_in_duplicates: number; share_of_positive_sales_pct: number; assumption: string };
  flow: FlowStep[]; views: { raw: number; ledger: number; purchases: number; identified: number };
  view_definitions: { id: string; name: string; definition: string; rows: number }[];
  totals: { purchase_sales_gbp: number; ledger_signed_gbp: number; cancellation_gbp: number; other_nonpositive_gbp: number; nonmerch_in_purchases_gbp: number; reconciles: boolean };
  nonmerch: { StockCode: string; lines: number; signed_amount: number; description: string | null; excluded_as_nonmerch: boolean }[];
  outliers: Row[]; top_lines: { StockCode: string; Description: string; Quantity: number; UnitPrice: number; LineAmount: number; Country: string }[];
  sample: Row[]; discretisation: Row[]; normalisation: Row[]; notes: string[];
}

export interface MonthCoverage { Month: string; days_in_month: number; calendar_days_covered: number; trading_days_observed: number; complete_month: boolean }
export interface OlapData {
  days: string[]; countries: string[];
  all_products_columns: string[]; all_products: [number, number, number, number, number][];
  products: { code: string; name: string; sales_gbp: number; quantity: number; invoices: number }[];
  product_columns: string[]; product_rows: [number, number, number, number, number, number][];
  month_coverage: MonthCoverage[];
  totals: { sales_gbp: number; quantity: number; invoices: number; merch_sales_gbp: number };
  reconciliation: Record<string, boolean>;
  examples: Record<string, Row[]>;
  star_schema: { fact: { name: string; columns: string[]; rows: number }; dimensions: { name: string; columns: string[]; rows: number; hierarchy: string }[] };
  scope: { all_products: string; single_product: string; unsupported: string; measures: Record<string, string>; top_n_reason: string; top_n_share_pct: number };
}

export interface KSweepRow { k: number; inertia: number; silhouette: number; min_cluster_size: number; min_cluster_share: number; max_cluster_share: number }
export interface Profile {
  cluster: number; customers: number; recency_median: number; recency_mean: number; frequency_median: number; frequency_mean: number;
  monetary_median: number; monetary_mean: number; monetary_total: number; customer_share_pct: number; sales_share_pct: number; segment_label: string;
}
export interface Segments {
  definitions: { Recency: string; Frequency: string; Monetary: string; reference_date: string; scope: string; customers: number };
  k_sweep: KSweepRow[]; k_selected: number; k_best_silhouette: number;
  k_comparison: Record<string, { customers: number; recency_median: number; frequency_median: number; monetary_median: number; customer_share_pct: number; sales_share_pct: number }[]>;
  selection: { rule: string; silhouette_k2: number; silhouette_selected: number; selected_k_maximises_silhouette_overall: boolean; honest_note: string };
  profiles: Profile[]; pca_variance: { component: string; explained_variance_ratio: number; cumulative: number }[];
  pca_loadings: Row[]; pca_sample: { columns: string[]; rows: [number, number, number][]; n_sample: number; n_total: number; method: string };
  skewness: Row[]; sensitivity: Record<string, number>; distance_demo: Row[]; notes: string[];
}

export interface ModelRow {
  model: string; variant: string; kind: "baseline" | "selected" | "simplified" | "sensitivity"; split: "validation" | "test";
  n: number; accuracy: number; macro_f1: number; balanced_accuracy: number; precision_pos: number; recall_pos: number; f1_pos: number;
  tn: number; fp: number; fn: number; tp: number; n_rules?: number | null; total_conditions?: number | null; mean_rule_length?: number | null;
}
export interface Coverage { raw_coverage: number; effective_coverage: number; raw_precision: number | null; effective_precision: number | null }
export interface RuleRow { order: number; rule: string; n_conditions: number; predicted_class: 0 | 1; train_original?: Coverage; validation?: Coverage; test?: Coverage; all_eligible_customers?: Coverage }
export interface Diff { accuracy_diff: number; accuracy_diff_ci95: [number, number]; macro_f1_diff: number; macro_f1_diff_ci95: [number, number]; only_first_correct: number; only_second_correct: number; p_value_exact_mcnemar: number }
export interface Classification {
  target: { question: string; positive_class: 1; class_labels: Record<"0" | "1", string>; class_order: [0, 1]; cutoff: string; outcome_window: string; data_ends: string; eligible: number; not_eligible_new_customers: number; features: string[]; never_used: string[] };
  class_balance: { positive_class: 1; positive_meaning: string; negative_class: 0; class0_count: number; class1_count: number; class0_pct: number; class1_pct: number; majority_class: 0 | 1 };
  splits: { split: string; customers: number; class0_no_purchase: number; class1_purchase: number; class0_pct: number; class1_pct: number }[];
  imbalance: { minority_share: number; criterion: string; meaningful_imbalance: boolean; majority_to_minority_ratio: number };
  oversampling: { train_original_counts: [number, number]; train_oversampled_counts: [number, number]; validation_counts_unchanged: [number, number]; test_counts_unchanged: [number, number] };
  variant_selection: Record<string, { val_macro_f1_original: number; val_macro_f1_oversampled: number; rule: string; selected_variant: string }>;
  models: ModelRow[];
  significance: {
    method: string; n_test: number; bootstrap_resamples: number;
    baseline: { accuracy: number; accuracy_ci95: [number, number]; macro_f1: number; macro_f1_ci95: [number, number] };
    c45: { accuracy: number; accuracy_ci95: [number, number]; macro_f1: number; macro_f1_ci95: [number, number] };
    cn2: { accuracy: number; accuracy_ci95: [number, number]; macro_f1: number; macro_f1_ci95: [number, number] };
    c45_minus_baseline: Diff; cn2_minus_baseline: Diff; c45_minus_cn2: Diff;
  };
  selected_params: Record<string, Record<string, number | string>>;
  c45: { label: string; tree: string; leaves: number; depth: number; root: { feature: string; threshold: number; gain: number; gain_ratio: number; parent_counts: [number, number] }; rules: RuleRow[]; rules_simplified: RuleRow[]; settings: Record<string, number | string>; deviations: string[] };
  cn2: { label: string; settings: Record<string, number | string>; bin_edges: Record<string, number[]>; rules: RuleRow[]; rules_simplified: RuleRow[]; preprocessing: string[] };
  simplification: { criterion: string; log: Row[]; summary: Record<string, { n_rules: number; total_conditions: number }> };
  safeguards: string[]; limitations: string[];
}

export interface BasketRule { a: { code: string; name: string }[]; c: { code: string; name: string }[]; support: number; confidence: number; lift: number; baskets: number; n_antecedent: number; n_consequent: number; len: number }
export interface Basket {
  definition: Record<string, string | boolean>;
  stats: { eligible_baskets: number; invoices_in_positive_view: number; invoices_dropped_no_merchandise: number; distinct_products: number; single_item_baskets: number; repeated_lines_collapsed: number; basket_stats: { mean: number; median: number; max: number } };
  thresholds: { min_support: number; min_support_baskets: number; min_confidence: number; max_itemset_length: number; algorithm: string };
  counts: { frequent_itemsets: number; itemsets_by_length: Record<string, number>; rules: number };
  threshold_counts: Row[]; basket_sizes: { basket_size: string; baskets: number; share_pct: number }[];
  formulas: { support: string; confidence: string; lift: string };
  rules: BasketRule[]; top_ranked: Row[]; manual_verification: Row[]; interpretations: { rule: string; text: string }[]; caveats: string[];
}

export interface DownloadItem { label: string; file: string | null; status: "final" | "draft" | "withheld" | "unavailable"; note: string; size_bytes?: number; sha256?: string }
export interface Methodology {
  requirements: { component: string; work: string; code: string; page: string }[];
  references: { topic: string; citation: string; url: string }[];
  commands: string[];
  provenance: { dataset: string; retail_context: string; licence_note: string };
  libraries: { name: string; version: string; role: string }[];
  contributors: { name: string; note: string }[];
  downloads: DownloadItem[]; limitations: string[];
  meta: { exported_at_utc: string; pipeline_run_utc: string; data_sha256: string; source_url: string; doi: string; dataset_rows: number; pipeline_checks_passed: boolean; pytest: { returncode: number; summary: string } | string; versions: Record<string, string>; seed: number; export_files: string[] };
}
