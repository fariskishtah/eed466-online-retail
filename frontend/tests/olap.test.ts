import { describe, expect, it } from "vitest";
import { load } from "./helpers";
import { aggregate, isComplete, monthsOf, periodKey, selectedRows, summarise, type Filters } from "@/lib/olap";
import type { OlapData } from "@/lib/types";

const d = load<OlapData>("olap.json");
const months = monthsOf(d);
const base: Filters = { productIdx: null, countries: null, from: months[0], to: months[months.length - 1], grain: "month" };

describe("OLAP filters", () => {
  it("unfiltered cube reproduces exported totals", () => {
    const s = summarise(selectedRows(d, base));
    expect(s.sales_gbp).toBeCloseTo(d.totals.sales_gbp, 0);
    expect(s.invoices).toBe(d.totals.invoices);
    expect(s.quantity).toBe(d.totals.quantity);
  });
  it("country filter changes the result and parts add up to the whole", () => {
    const uk = d.countries.indexOf("United Kingdom");
    const only = summarise(selectedRows(d, { ...base, countries: [uk] }));
    const rest = summarise(selectedRows(d, { ...base, countries: d.countries.map((_, i) => i).filter((i) => i !== uk) }));
    expect(only.sales_gbp).toBeLessThan(d.totals.sales_gbp);
    expect(only.sales_gbp + rest.sales_gbp).toBeCloseTo(d.totals.sales_gbp, 0);
    expect(only.invoices + rest.invoices).toBe(d.totals.invoices);   // additive across countries
  });
  it("roll-up preserves totals at every grain", () => {
    for (const grain of ["year", "quarter", "month", "day"] as const) {
      const cells = aggregate(d, { ...base, grain });
      expect(cells.reduce((a, c) => a + c.sales_gbp, 0)).toBeCloseTo(d.totals.sales_gbp, 0);
      expect(cells.reduce((a, c) => a + c.invoices, 0)).toBe(d.totals.invoices);
    }
  });
  it("AOV is sales / distinct invoices, not an average of period AOVs", () => {
    const cells = aggregate(d, { ...base, grain: "quarter" });
    const total = summarise(selectedRows(d, base));
    const naive = cells.reduce((a, c) => a + (c.aov_gbp ?? 0), 0) / cells.length;
    expect(total.aov_gbp).toBeCloseTo(d.totals.sales_gbp / d.totals.invoices, 6);
    expect(Math.abs(naive - (total.aov_gbp ?? 0))).toBeGreaterThan(0.01);
    for (const c of cells) expect(c.aov_gbp).toBeCloseTo(c.sales_gbp / c.invoices, 8);
  });
  it("distinct invoices are NOT additive across products (so multi-product selection is unsupported)", () => {
    expect(d.reconciliation.invoice_additive_across_products).toBe(false);
    const inv = d.products.reduce((a, p) => a + p.invoices, 0);
    expect(inv).toBeGreaterThan(d.totals.invoices);   // summing per-product counts would double count
  });
  it("single-product filter matches the exported product totals", () => {
    d.products.slice(0, 5).forEach((p, i) => {
      const s = summarise(selectedRows(d, { ...base, productIdx: i }));
      expect(s.sales_gbp).toBeCloseTo(p.sales_gbp, 0);
      expect(s.invoices).toBe(p.invoices);
    });
  });
  it("month range filter restricts results; empty selection is zero rows, not NaN", () => {
    const one = summarise(selectedRows(d, { ...base, from: "2011-03", to: "2011-03" }));
    expect(one.sales_gbp).toBeGreaterThan(0);
    expect(one.sales_gbp).toBeLessThan(d.totals.sales_gbp);
    const none = summarise(selectedRows(d, { ...base, countries: [] }));
    expect(none).toEqual({ sales_gbp: 0, quantity: 0, invoices: 0, aov_gbp: null, cells: 0 });
  });
  it("flags partial periods from the data range", () => {
    const min = d.days[0], max = d.days[d.days.length - 1];
    expect(isComplete("2011-12", min, max)).toBe(false);
    expect(isComplete("2011-11", min, max)).toBe(true);
    expect(isComplete("2010", min, max)).toBe(false);
    expect(periodKey("2011-08-15", "quarter")).toBe("2011Q3");
  });
});
