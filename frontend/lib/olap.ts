/** Accurate aggregation over the exported cubes. Distinct-invoice counts are only summed across
 *  days and countries (each invoice belongs to exactly one day and country) and never across products. */
import type { OlapData } from "./types";

export type Grain = "year" | "quarter" | "month" | "day";
export interface Filters { productIdx: number | null; countries: number[] | null; from: string; to: string; grain: Grain }
export interface Cell { key: string; sales_gbp: number; quantity: number; invoices: number; aov_gbp: number | null; complete: boolean }
export interface Summary { sales_gbp: number; quantity: number; invoices: number; aov_gbp: number | null; cells: number }

export const periodKey = (day: string, grain: Grain): string => {
  const [y, m] = day.split("-").map(Number);
  if (grain === "year") return String(y);
  if (grain === "quarter") return `${y}Q${Math.floor((m - 1) / 3) + 1}`;
  if (grain === "month") return day.slice(0, 7);
  return day;
};

/** First and last calendar day of a period key. */
export function periodBounds(key: string): [string, string] {
  const iso = (d: Date) => d.toISOString().slice(0, 10);
  if (/^\d{4}$/.test(key)) return [`${key}-01-01`, `${key}-12-31`];
  if (/^\d{4}Q\d$/.test(key)) {
    const y = Number(key.slice(0, 4)), q = Number(key.slice(5));
    return [iso(new Date(Date.UTC(y, (q - 1) * 3, 1))), iso(new Date(Date.UTC(y, q * 3, 0)))];
  }
  if (/^\d{4}-\d{2}$/.test(key)) {
    const y = Number(key.slice(0, 4)), m = Number(key.slice(5));
    return [iso(new Date(Date.UTC(y, m - 1, 1))), iso(new Date(Date.UTC(y, m, 0)))];
  }
  return [key, key];
}

/** A period is complete only if the dataset's date range covers every calendar day of it. */
export function isComplete(key: string, dataMin: string, dataMax: string): boolean {
  const [a, b] = periodBounds(key);
  return a >= dataMin && b <= dataMax;
}

export function selectedRows(d: OlapData, f: Filters): { day: string; sales: number; qty: number; inv: number }[] {
  const cset = f.countries ? new Set(f.countries) : null;
  const out: { day: string; sales: number; qty: number; inv: number }[] = [];
  const inRange = (day: string) => day.slice(0, 7) >= f.from && day.slice(0, 7) <= f.to;
  if (f.productIdx === null) {
    for (const [di, ci, s, q, n] of d.all_products) {
      const day = d.days[di];
      if (inRange(day) && (!cset || cset.has(ci))) out.push({ day, sales: s, qty: q, inv: n });
    }
  } else {
    for (const [pi, di, ci, s, q, n] of d.product_rows) {
      const day = d.days[di];
      if (pi === f.productIdx && inRange(day) && (!cset || cset.has(ci))) out.push({ day, sales: s, qty: q, inv: n });
    }
  }
  return out;
}

export function summarise(rows: { sales: number; qty: number; inv: number }[]): Summary {
  let sales = 0, qty = 0, inv = 0;
  for (const r of rows) { sales += r.sales; qty += r.qty; inv += r.inv; }
  return { sales_gbp: sales, quantity: qty, invoices: inv, aov_gbp: inv > 0 ? sales / inv : null, cells: rows.length };
}

export function aggregate(d: OlapData, f: Filters): Cell[] {
  const rows = selectedRows(d, f);
  const dataMin = d.days[0], dataMax = d.days[d.days.length - 1];
  const map = new Map<string, { sales: number; qty: number; inv: number }>();
  for (const r of rows) {
    const k = periodKey(r.day, f.grain);
    const c = map.get(k) ?? { sales: 0, qty: 0, inv: 0 };
    c.sales += r.sales; c.qty += r.qty; c.inv += r.inv;
    map.set(k, c);
  }
  return [...map.entries()].sort(([a], [b]) => (a < b ? -1 : 1)).map(([key, c]) => ({
    key, sales_gbp: c.sales, quantity: c.qty, invoices: c.inv, aov_gbp: c.inv > 0 ? c.sales / c.inv : null, complete: isComplete(key, dataMin, dataMax),
  }));
}

/** Months available for the range selectors, derived from the exported days. */
export const monthsOf = (d: OlapData): string[] => [...new Set(d.days.map((x) => x.slice(0, 7)))].sort();
