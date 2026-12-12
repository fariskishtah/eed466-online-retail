"use client";
import { useMemo, useState } from "react";
import { OlapChart, PartialLegend } from "@/components/charts";
import { Callout, Card } from "@/components/ui";
import SortableTable from "@/components/SortableTable";
import { useJson } from "@/components/useJson";
import { aggregate, monthsOf, selectedRows, summarise, type Filters, type Grain } from "@/lib/olap";
import { fmtGbp, fmtInt, fmtMonth } from "@/lib/format";
import type { OlapData } from "@/lib/types";

type Measure = "sales_gbp" | "quantity" | "invoices" | "aov_gbp";

export default function OlapExplorer() {
  const st = useJson<OlapData>("olap.json");
  if (st.status === "loading") return <div role="status" className="h-96 animate-pulse rounded-xl border border-line bg-card" aria-label="Loading aggregated cube" />;
  if (st.status === "error") return <Callout tone="warn" title="Data unavailable">The cube file could not be loaded ({st.message}). No substitute values are shown.</Callout>;
  return <Explorer d={st.data} />;
}

const GRAINS: { v: Grain; l: string }[] = [{ v: "year", l: "Year" }, { v: "quarter", l: "Quarter" }, { v: "month", l: "Month" }, { v: "day", l: "Day" }];

function Explorer({ d }: { d: OlapData }) {
  const months = useMemo(() => monthsOf(d), [d]);
  const ukIdx = d.countries.indexOf("United Kingdom");
  const idx = (n: string) => d.countries.indexOf(n);
  const first = months[0], last = months[months.length - 1];
  const DEFAULT: Filters = { productIdx: null, countries: null, from: first, to: last, grain: "month" };
  const [f, setF] = useState<Filters>(DEFAULT);
  const [measure, setMeasure] = useState<Measure>("sales_gbp");
  const [preset, setPreset] = useState<string>("");
  const [cq, setCq] = useState("");
  const set = (p: Partial<Filters>, name = "") => { setF((x) => ({ ...x, ...p })); setPreset(name); };
  const isDefault = f.productIdx === null && f.countries === null && f.from === first && f.to === last && f.grain === "month";

  const product = f.productIdx === null ? null : d.products[f.productIdx];
  const MEASURES: Record<Measure, { label: string; short: string; fmt: (v: number | null) => string; def: string }> = {
    sales_gbp: { label: "Sales (GBP)", short: "Sales", fmt: (v) => fmtGbp(v), def: "Σ quantity × unit price" },
    quantity: { label: "Quantity (units)", short: "Quantity", fmt: (v) => fmtInt(v), def: "Σ units sold" },
    invoices: { label: product ? "Invoices containing the product" : "Distinct invoices", short: "Invoices", fmt: (v) => fmtInt(v), def: product ? "distinct invoices with at least one line of this product" : "distinct InvoiceNo in the selection" },
    aov_gbp: product
      ? { label: "Product value per invoice (GBP)", short: "Value / invoice", fmt: (v) => (v == null ? "n/a" : fmtGbp(v, 2)), def: "this product's sales ÷ invoices containing it; not the whole-order value" }
      : { label: "Average order value (GBP)", short: "AOV", fmt: (v) => (v == null ? "n/a" : fmtGbp(v, 2)), def: "sales ÷ distinct invoices of the same selection" },
  };

  const cells = useMemo(() => aggregate(d, f), [d, f]);
  const sum = useMemo(() => summarise(selectedRows(d, f)), [d, f]);
  const M = MEASURES[measure];
  const chartData = cells.map((c) => ({ key: f.grain === "month" ? fmtMonth(c.key) : c.key, value: c[measure], complete: c.complete }));
  const partial = cells.some((c) => !c.complete);
  const selCountries = f.countries ?? d.countries.map((_, i) => i);
  const noRows = sum.cells === 0;

  const presets: { name: string; kind: string; apply: () => void; desc: string }[] = [
    { name: "slice", kind: "Slice", desc: "Country = Germany, all months", apply: () => set({ countries: [idx("Germany")], productIdx: null, from: first, to: last, grain: "month" }, "slice") },
    { name: "dice", kind: "Dice", desc: "UK, Germany, France × Jan–Jun 2011", apply: () => set({ countries: [ukIdx, idx("Germany"), idx("France")], productIdx: null, from: "2011-01", to: "2011-06", grain: "month" }, "dice") },
    { name: "rollup", kind: "Roll-up", desc: "Months → quarters, all countries", apply: () => set({ countries: null, productIdx: null, from: first, to: last, grain: "quarter" }, "rollup") },
    { name: "drill", kind: "Drill-down", desc: "November 2011 → individual days", apply: () => set({ countries: null, productIdx: null, from: "2011-11", to: "2011-11", grain: "day" }, "drill") },
  ];
  const toggleCountry = (i: number) => {
    const cur = new Set(selCountries); if (cur.has(i)) cur.delete(i); else cur.add(i);
    set({ countries: cur.size === d.countries.length ? null : [...cur] });
  };
  const ctl = "mt-1 block w-full rounded-lg border border-line-strong bg-card px-3 py-2 text-sm text-navy-950 hover:border-teal-700";
  const lbl = "block text-xs font-semibold text-slate-muted";
  const countryText = f.countries === null ? `All ${d.countries.length} countries` : f.countries.length === 0 ? "No countries" : f.countries.length <= 3 ? f.countries.map((i) => d.countries[i]).join(", ") : `${f.countries.length} countries`;
  const summary = [product ? `${product.name}` : "All products", countryText, f.from === f.to ? fmtMonth(f.from) : `${fmtMonth(f.from)} – ${fmtMonth(f.to)}`, `by ${f.grain}`];
  const shownCountries = d.countries.map((c, i) => ({ c, i })).filter((x) => x.c.toLowerCase().includes(cq.trim().toLowerCase()));

  return (
    <div className="space-y-5">
      <div className="rounded-xl border border-line bg-card shadow-[var(--shadow-card)]">
        <div className="border-b border-line p-4 sm:p-5">
          <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-muted">Try an OLAP operation</div>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {presets.map((p) => (
              <button key={p.name} type="button" onClick={p.apply} aria-pressed={preset === p.name}
                className={`rounded-lg border px-3 py-2.5 text-left ${preset === p.name ? "border-teal-700 bg-teal-50 ring-1 ring-teal-700" : "border-line bg-card hover:border-teal-700"}`}>
                <div className="text-sm font-semibold text-navy-950">{p.kind}</div><div className="mt-0.5 text-xs leading-snug text-slate-muted">{p.desc}</div>
              </button>))}
          </div>
        </div>
        <div className="p-4 sm:p-5">
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-[2fr_1fr_1fr_1.5fr]">
            <label className={lbl}>Product (top {d.products.length} by sales)
              <select className={ctl} value={f.productIdx ?? ""} onChange={(e) => set({ productIdx: e.target.value === "" ? null : Number(e.target.value) })}>
                <option value="">All products (incl. postage and fees)</option>
                {d.products.map((p, i) => <option key={p.code} value={i}>{p.name} ({p.code})</option>)}
              </select></label>
            <label className={lbl}>From
              <select className={ctl} value={f.from} onChange={(e) => set({ from: e.target.value, to: e.target.value > f.to ? e.target.value : f.to })}>{months.map((m) => <option key={m} value={m}>{fmtMonth(m)}</option>)}</select></label>
            <label className={lbl}>To
              <select className={ctl} value={f.to} onChange={(e) => set({ to: e.target.value, from: e.target.value < f.from ? e.target.value : f.from })}>{months.map((m) => <option key={m} value={m}>{fmtMonth(m)}</option>)}</select></label>
            <fieldset>
              <legend className={lbl}>Time level</legend>
              <div className="mt-1 grid grid-cols-4 overflow-hidden rounded-lg border border-line-strong">
                {GRAINS.map((g) => <button key={g.v} type="button" aria-pressed={f.grain === g.v} onClick={() => set({ grain: g.v })} className={`px-1 py-2 text-[0.78rem] font-medium ${f.grain === g.v ? "bg-navy-900 text-white" : "bg-card text-navy-900 hover:bg-teal-50"}`}>{g.l}</button>)}
              </div>
            </fieldset>
          </div>
          <details className="mt-4 rounded-lg border border-line">
            <summary className="flex cursor-pointer items-center justify-between gap-2 px-3 py-2 text-sm font-medium text-navy-900"><span><span className="chev mr-1.5 text-teal-700" aria-hidden>›</span>Countries</span><span className="text-slate-muted">{countryText}</span></summary>
            <div className="border-t border-line p-3">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <input type="search" value={cq} onChange={(e) => setCq(e.target.value)} placeholder="Find a country" aria-label="Find a country" className="w-44 rounded-lg border border-line-strong px-3 py-1.5" />
                {[["All", null], ["UK only", [ukIdx]], ["All except UK", d.countries.map((_, i) => i).filter((i) => i !== ukIdx)]].map(([l, v]) => (
                  <button key={String(l)} type="button" onClick={() => set({ countries: v as number[] | null })} className="rounded-full border border-line px-3 py-1 text-xs font-medium hover:border-teal-700">{String(l)}</button>))}
              </div>
              <ul className="mt-3 grid max-h-56 grid-cols-2 gap-x-3 gap-y-1 overflow-auto text-sm sm:grid-cols-3 lg:grid-cols-4">
                {shownCountries.map(({ c, i }) => <li key={c}><label className="flex items-center gap-2 rounded px-1 py-0.5 hover:bg-canvas"><input type="checkbox" className="accent-teal-700" checked={selCountries.includes(i)} onChange={() => toggleCountry(i)} />{c}</label></li>)}
                {shownCountries.length === 0 && <li className="col-span-full text-slate-muted">No country matches “{cq}”.</li>}
              </ul>
            </div>
          </details>
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-3">
            <p className="text-sm text-navy-900" aria-live="polite"><span className="font-semibold">Current view:</span> {summary.join(" · ")}</p>
            <button type="button" onClick={() => { setF(DEFAULT); setPreset(""); setCq(""); }} disabled={isDefault} className="rounded-lg border border-line-strong px-3 py-1.5 text-sm font-medium text-navy-900 hover:border-teal-700 disabled:opacity-40">Reset filters</button>
          </div>
        </div>
      </div>

      {product && <Callout title="Single-product view">Measures cover only lines of <b>{product.name}</b>. “Invoices” counts invoices that contain this product, and the value per invoice is this product&apos;s sales divided by those invoices, not the value of the whole order.</Callout>}
      {partial && <Callout tone="warn" title="Partial period in the selection">Amber bars cover a period the data does not fully span (December 2011 stops on 9 December). Compare them with care.</Callout>}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-live="polite">
        {(["sales_gbp", "quantity", "invoices", "aov_gbp"] as Measure[]).map((m) => (
          <div key={m} className={`rounded-xl border bg-card p-4 shadow-[var(--shadow-card)] ${measure === m ? "border-teal-700" : "border-line"}`}>
            <div className="text-xs font-medium text-slate-muted">{MEASURES[m].label}</div>
            <div className="num mt-1 text-[1.45rem] font-semibold text-navy-950">{noRows ? "n/a" : MEASURES[m].fmt(m === "sales_gbp" ? sum.sales_gbp : m === "quantity" ? sum.quantity : m === "invoices" ? sum.invoices : sum.aov_gbp)}</div>
            <div className="mt-1 text-xs leading-snug text-slate-muted">{MEASURES[m].def}</div></div>))}
      </div>

      <Card title={`${M.label} by ${f.grain}`} action={<PartialLegend />}>
        <div className="mb-4 flex flex-wrap gap-1 rounded-lg bg-canvas p-1" role="group" aria-label="Chart measure">
          {(Object.keys(MEASURES) as Measure[]).map((m) => <button key={m} type="button" aria-pressed={measure === m} onClick={() => setMeasure(m)} className={`rounded-md px-3 py-1.5 text-sm font-medium ${measure === m ? "bg-card text-teal-800 shadow-sm ring-1 ring-line" : "text-navy-700 hover:text-navy-950"}`}>{MEASURES[m].short}</button>)}
        </div>
        {noRows ? <Callout tone="warn" title="Empty selection">No sales exist for this combination (a true zero, not missing data). Widen the filters or press Reset filters.</Callout>
          : <OlapChart data={chartData} measure={M.label} format={M.fmt} label={`${M.label} by ${f.grain} for ${summary.join(", ")}`} />}
      </Card>

      {!noRows && (
        <div>
          <h3 className="mb-2 text-sm font-semibold text-navy-950">Aggregated cells ({fmtInt(cells.length)} {f.grain === "day" ? "days with sales" : `${f.grain}s`})</h3>
          <SortableTable dense pageSize={f.grain === "day" ? 31 : 20} caption="Aggregated cells for the current selection" cols={[
            { key: "period", label: "Period", sort: (c) => c.key, render: (c) => <>{c.key}{!c.complete && <span className="ml-2 rounded bg-amber-100 px-1.5 py-0.5 text-[0.7rem] font-semibold text-amber-800">partial</span>}</> },
            { key: "sales", label: "Sales", align: "right", sort: (c) => c.sales_gbp, render: (c) => fmtGbp(c.sales_gbp) },
            { key: "quantity", label: "Quantity", align: "right", sort: (c) => c.quantity, render: (c) => fmtInt(c.quantity) },
            { key: "invoices", label: product ? "Invoices with product" : "Invoices", align: "right", sort: (c) => c.invoices, render: (c) => fmtInt(c.invoices) },
            { key: "aov", label: product ? "Value / invoice" : "AOV", align: "right", sort: (c) => c.aov_gbp ?? -1, render: (c) => (c.aov_gbp == null ? "n/a" : fmtGbp(c.aov_gbp, 2)) }]} rows={cells} />
        </div>
      )}
    </div>
  );
}
