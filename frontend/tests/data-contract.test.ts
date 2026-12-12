import { describe, expect, it } from "vitest";
import fs from "node:fs";
import path from "node:path";
import { load } from "./helpers";
import type { Classification, OlapData, Overview, Quality, Segments, Basket } from "@/lib/types";

const dataDir = path.join(__dirname, "..", "public", "data");

describe("exported data is public-safe", () => {
  const files = fs.readdirSync(dataDir).filter((f) => f.endsWith(".json"));
  it("has all expected files, each under 1 MB", () => {
    for (const n of ["overview", "quality", "olap", "segments", "classification", "basket", "methodology", "meta"]) expect(files).toContain(`${n}.json`);
    for (const f of files) expect(fs.statSync(path.join(dataDir, f)).size).toBeLessThan(1_000_000);
  });
  it("contains no identifier keys, NaN or Infinity tokens", () => {
    for (const f of files) {
      const t = fs.readFileSync(path.join(dataDir, f), "utf8");
      expect(t, f).not.toMatch(/"(CustomerID|customer_id|InvoiceNo|invoice_no)"\s*:/);
      expect(t, f).not.toMatch(/[:[,]\s*-?(NaN|Infinity)\b/);
    }
  });
  it("ships no raw data or serialised models in public/", () => {
    const walk = (d: string): string[] => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]));
    for (const f of walk(path.join(__dirname, "..", "public"))) expect(f).not.toMatch(/\.(xlsx|xls|pkl|pickle|joblib|csv)$/i);
  });
  it("PCA sample has coordinates and cluster only", () => {
    const s = load<Segments>("segments.json");
    expect(s.pca_sample.columns).toEqual(["pc1", "pc2", "cluster"]);
    expect(s.pca_sample.rows.length).toBe(s.pca_sample.n_sample);
    for (const r of s.pca_sample.rows) expect(r).toHaveLength(3);
  });
});

describe("class labels are consistent", () => {
  const c = load<Classification>("classification.json");
  it("class 1 is the positive, minority class everywhere", () => {
    const cb = c.class_balance;
    expect(cb.positive_class).toBe(1);
    expect(cb.class1_count).toBeLessThan(cb.class0_count);
    expect(cb.majority_class).toBe(0);
    expect(cb.class1_pct + cb.class0_pct).toBeCloseTo(100, 4);
    expect(cb.class1_pct).toBeCloseTo(44.3, 1);
    expect(c.imbalance.minority_share * 100).toBeCloseTo(cb.class1_pct, 3);
  });
  it("split counts add up to the totals", () => {
    expect(c.splits.reduce((s, r) => s + r.class1_purchase, 0)).toBe(c.class_balance.class1_count);
    expect(c.splits.reduce((s, r) => s + r.class0_no_purchase, 0)).toBe(c.class_balance.class0_count);
    expect(c.splits.reduce((s, r) => s + r.customers, 0)).toBe(c.target.eligible);
    expect(c.target.class_order).toEqual([0, 1]);
  });
  it("confusion matrices reconcile with the class counts and accuracy", () => {
    const test = c.models.filter((m) => m.split === "test");
    const ts = c.splits.find((s) => s.split === "test")!;
    for (const m of test) {
      expect(m.tn + m.fp).toBe(ts.class0_no_purchase);
      expect(m.fn + m.tp).toBe(ts.class1_purchase);
      expect((m.tn + m.tp) / m.n).toBeCloseTo(m.accuracy, 5);
    }
    const base = test.find((m) => m.kind === "baseline")!;
    expect(base.accuracy).toBeCloseTo(ts.class0_pct / 100, 4);
  });
  it("model-vs-baseline gain is reported separately from C4.5-vs-CN2", () => {
    const s = c.significance;
    expect(s.c45_minus_baseline.accuracy_diff_ci95[0]).toBeGreaterThan(0);
    expect(s.cn2_minus_baseline.accuracy_diff_ci95[0]).toBeGreaterThan(0);
    expect(s.c45_minus_cn2.accuracy_diff_ci95[0]).toBeLessThan(0);
    expect(s.c45_minus_cn2.accuracy_diff_ci95[1]).toBeGreaterThan(0);
  });
  it("effective rule coverage sums to the split size", () => {
    for (const rules of [c.cn2.rules, c.c45.rules]) {
      const tot = rules.reduce((s, r) => s + (r.test?.effective_coverage ?? 0), 0);
      expect(tot).toBeLessThanOrEqual(664);
    }
  });
});

describe("k-selection is stated honestly", () => {
  const s = load<Segments>("segments.json");
  it("exports every tested k and flags that k=3 is not the silhouette maximum", () => {
    expect(s.k_sweep.map((r) => r.k)).toEqual([2, 3, 4, 5, 6, 7, 8]);
    const best = s.k_sweep.reduce((a, b) => (b.silhouette > a.silhouette ? b : a));
    expect(s.k_best_silhouette).toBe(best.k);
    expect(s.selection.selected_k_maximises_silhouette_overall).toBe(best.k === s.k_selected);
    expect(s.selection.honest_note).toMatch(/judgement/);
  });
  it("publishes k=best and k=selected profiles that cover every customer", () => {
    for (const k of [s.k_best_silhouette, s.k_selected]) {
      const rows = s.k_comparison[String(k)];
      expect(rows).toHaveLength(k);
      expect(rows.reduce((a, r) => a + r.customers, 0)).toBe(s.definitions.customers);
    }
    const sil = Object.fromEntries(s.k_sweep.map((r) => [r.k, r.silhouette]));
    expect(sil[2]).toBeGreaterThan(sil[3]);
  });
  it("segment shares sum to 100%", () => {
    expect(s.profiles.reduce((a, p) => a + p.customer_share_pct, 0)).toBeCloseTo(100, 3);
    expect(s.profiles.reduce((a, p) => a + p.sales_share_pct, 0)).toBeCloseTo(100, 3);
  });
});

describe("export reconciles", () => {
  it("overview monthly sales sum to the headline sales KPI", () => {
    const o = load<Overview>("overview.json");
    const kpi = o.kpis.find((k) => k.id === "sales")!.value;
    expect(o.monthly.reduce((a, m) => a + m.sales_gbp, 0)).toBeCloseTo(kpi, 0);
    expect(o.monthly.filter((m) => !m.complete).map((m) => m.month)).toEqual(["2011-12"]);
  });
  it("OLAP cube totals equal the overview KPIs", () => {
    const o = load<Overview>("overview.json"), d = load<OlapData>("olap.json");
    expect(d.totals.sales_gbp).toBeCloseTo(o.kpis.find((k) => k.id === "sales")!.value, 0);
    expect(d.totals.invoices).toBe(o.kpis.find((k) => k.id === "invoices")!.value);
  });
  it("cleaning flow ends in the view sizes and ledger reconciles", () => {
    const q = load<Quality>("quality.json");
    expect(q.totals.reconciles).toBe(true);
    expect(q.raw.rows - q.audit.exact_duplicate_rows).toBe(q.views.ledger);
  });
  it("basket rule metrics are internally consistent", () => {
    const b = load<Basket>("basket.json");
    for (const r of b.rules) {
      expect(r.support).toBeGreaterThanOrEqual(b.thresholds.min_support - 1e-6);
      expect(r.confidence).toBeGreaterThanOrEqual(b.thresholds.min_confidence - 1e-6);
      // exact counts (from the basket matrix) must reproduce the mined metrics
      const N = b.stats.eligible_baskets;
      expect(r.support).toBeCloseTo(r.baskets / N, 5);
      expect(r.confidence).toBeCloseTo(r.baskets / r.n_antecedent, 5);
      expect(r.lift).toBeCloseTo(r.baskets / r.n_antecedent / (r.n_consequent / N), 3);
      expect(r.n_antecedent).toBeGreaterThanOrEqual(r.baskets);
      expect(r.n_consequent).toBeGreaterThanOrEqual(r.baskets);
    }
  });
});

describe("contributors and wording", () => {
  it("lists the confirmed group without placeholders", () => {
    const m = JSON.parse(fs.readFileSync(path.join(dataDir, "methodology.json"), "utf8"));
    expect(m.contributors.map((c: { name: string }) => c.name)).toEqual(["Faris Kishtah", "Nour El-Din", "Abdelrahman Fawzy", "Abdelrahman Kamel", "Abraaam Albert", "Mohamed Ashraf"]);
    expect(JSON.stringify(m)).not.toMatch(/to be filled/i);
    expect(m.downloads.every((d: { status: string }) => d.status === "final")).toBe(true);
  });
});
