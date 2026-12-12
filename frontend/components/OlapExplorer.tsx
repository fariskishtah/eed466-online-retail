"use client";
import { useMemo, useState } from "react";
import { OlapChart } from "@/components/charts";
import { Callout, Card, DataTable } from "@/components/ui";
import { useJson } from "@/components/useJson";
import { aggregate, monthsOf, selectedRows, summarise, type Filters, type Grain } from "@/lib/olap";
import { fmtGbp, fmtInt, fmtMonth } from "@/lib/format";
import type { OlapData } from "@/lib/types";

type Measure = "sales_gbp" | "quantity" | "invoices" | "aov_gbp";
const MEASURES: Record<Measure, { label: string; fmt: (v: number | null) => string; def: string }> = {
  sales_gbp: { label: "Sales (GBP)", fmt: (v) => fmtGbp(v), def: "Σ quantity × unit price" },
  quantity: { label: "Quantity (units)", fmt: (v) => fmtInt(v), def: "Σ units" },
  invoices: { label: "Distinct invoices", fmt: (v) => fmtInt(v), def: "distinct InvoiceNo in the selection" },
  aov_gbp: { label: "Average order value (GBP)", fmt: (v) => (v == null ? "n/a" : fmtGbp(v, 2)), def: "sales ÷ distinct invoices of the same selection" },
};

export default function OlapExplorer() {
  const st = useJson<OlapData>("olap.json");
  if (st.status === "loading") return <p role="status" className="text-sm text-slate-muted">Loading aggregated cube…</p>;
  if (st.status === "error") return <Callout tone="warn" title="Data unavailable">The cube file could not be loaded ({st.message}). No substitute values are shown.</Callout>;
  return <Explorer d={st.data} />;
}

function Explorer({ d }: { d: OlapData }) {
  const months = useMemo(() => monthsOf(d), [d]);
  const ukIdx = d.countries.indexOf("United Kingdom");
  const idx = (n: string) => d.countries.indexOf(n);
  const first = months[0], last = months[months.length - 1];
  const [f, setF] = useState<Filters>({ productIdx: null, countries: null, from: first, to: last, grain: "month" });
  const [measure, setMeasure] = useState<Measure>("sales_gbp");
  const [preset, setPreset] = useState<string>("");
  const set = (p: Partial<Filters>, name = "") => { setF((x) => ({ ...x, ...p })); setPreset(name); };

  const cells = useMemo(() => aggregate(d, f), [d, f]);
  const sum = useMemo(() => summarise(selectedRows(d, f)), [d, f]);
  const M = MEASURES[measure];
  const chartData = cells.map((c) => ({ key: c.key, value: c[measure], complete: c.complete }));
  const partial = cells.some((c) => !c.complete);
  const selCountries = f.countries ?? d.countries.map((_, i) => i);
  const noRows = sum.cells === 0;

  const presets: { name: string; kind: string; apply: () => void; desc: string }[] = [
    { name: "slice", kind: "Slice", desc: "Fix one dimension: country = Germany, all months.", apply: () => set({ countries: [idx("Germany")], productIdx: null, from: first, to: last, grain: "month" }, "slice") },
    { name: "dice", kind: "Dice", desc: "Select on several dimensions: UK, Germany, France; Jan–Jun 2011.", apply: () => set({ countries: [ukIdx, idx("Germany"), idx("France")], productIdx: null, from: "2011-01", to: "2011-06", grain: "month" }, "dice") },
    { name: "rollup", kind: "Roll-up", desc: "Aggregate months up to quarters (all countries).", apply: () => set({ countries: null, productIdx: null, from: first, to: last, grain: "quarter" }, "rollup") },
    { name: "drill", kind: "Drill-down", desc: "Go from months to individual days within Nov 2011.", apply: () => set({ countries: null, productIdx: null, from: "2011-11", to: "2011-11", grain: "day" }, "drill") },
  ];
  const toggleCountry = (i: number) => {
    const cur = new Set(selCountries); if (cur.has(i)) cur.delete(i); else cur.add(i);
    set({ countries: cur.size === d.countries.length ? null : [...cur] });
  };
  const sel = "rounded-md border border-line bg-card px-2 py-1.5 text-sm";

  return (
    <div className="space-y-6">
      <Card title="Operations">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {presets.map((p) => (
            <button key={p.name} type="button" onClick={p.apply} aria-pressed={preset === p.name}
              className={`rounded-lg border p-3 text-left ${preset === p.name ? "border-teal-700 bg-teal-50" : "border-line bg-card hover:border-teal-700"}`}>
              <div className="text-sm font-semibold text-navy-950">{p.kind}</div><div className="mt-1 text-xs leading-snug text-slate-muted">{p.desc}</div>
            </button>))}
        </div>
      </Card>

      <Card title="Filters">
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          <label className="text-sm">Product
            <select className={`${sel} mt-1 block w-full`} value={f.productIdx ?? ""} onChange={(e) => set({ productIdx: e.target.value === "" ? null : Number(e.target.value) })}>
              <option value="">All products</option>
              {d.products.map((p, i) => <option key={p.code} value={i}>{p.name} ({p.code})</option>)}
            </select></label>
          <label className="text-sm">From
            <select className={`${sel} mt-1 block w-full`} value={f.from} onChange={(e) => set({ from: e.target.value, to: e.target.value > f.to ? e.target.value : f.to })}>{months.map((m) => <option key={m} value={m}>{fmtMonth(m)}</option>)}</select></label>
          <label className="text-sm">To
            <select className={`${sel} mt-1 block w-full`} value={f.to} onChange={(e) => set({ to: e.target.value, from: e.target.value < f.from ? e.target.value : f.from })}>{months.map((m) => <option key={m} value={m}>{fmtMonth(m)}</option>)}</select></label>
          <label className="text-sm">Time level
            <select className={`${sel} mt-1 block w-full`} value={f.grain} onChange={(e) => set({ grain: e.target.value as Grain })}>
              <option value="year">Year</option><option value="quarter">Quarter</option><option value="month">Month</option><option value="day">Day</option></select></label>
        </div>
        <details className="mt-4">
          <summary className="cursor-pointer text-sm font-medium text-teal-700">Countries: {f.countries ? `${f.countries.length} selected` : "all 38"}</summary>
          <div className="mt-2 flex gap-3 text-sm"><button className="text-teal-700 underline" onClick={() => set({ countries: null })}>Select all</button><button className="text-teal-700 underline" onClick={() => set({ countries: [ukIdx] })}>UK only</button><button className="text-teal-700 underline" onClick={() => set({ countries: d.countries.map((_, i) => i).filter((i) => i !== ukIdx) })}>All except UK</button></div>
          <ul className="mt-2 grid max-h-56 grid-cols-2 gap-1 overflow-auto text-sm md:grid-cols-4">
            {d.countries.map((c, i) => <li key={c}><label className="flex items-center gap-2"><input type="checkbox" checked={selCountries.includes(i)} onChange={() => toggleCountry(i)} />{c}</label></li>)}
          </ul>
        </details>
        <p className="mt-3 text-xs leading-relaxed text-slate-muted">Supported: one product (or all products) × any countries × any month range × any time level. Selecting several products is not offered because distinct-invoice counts and AOV cannot be added across products without invoice-level data.</p>
      </Card>

      {partial && <Callout tone="warn" title="Partial period in the selection">Amber bars cover a period the data does not fully span (December 2011 stops on 9 December). Compare them with care.</Callout>}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" aria-live="polite">
        {(["sales_gbp", "quantity", "invoices", "aov_gbp"] as Measure[]).map((m) => (
          <div key={m} className="rounded-lg border border-line bg-card p-4"><div className="text-xs font-medium uppercase tracking-wide text-slate-muted">{MEASURES[m].label}</div>
            <div className="num mt-1 text-2xl font-semibold">{noRows ? "n/a" : MEASURES[m].fmt(m === "sales_gbp" ? sum.sales_gbp : m === "quantity" ? sum.quantity : m === "invoices" ? sum.invoices : sum.aov_gbp)}</div>
            <div className="mt-1 text-xs text-slate-muted">{MEASURES[m].def}</div></div>))}
      </div>

      <Card title={`${M.label} by ${f.grain}`}>
        <div className="mb-3 flex flex-wrap gap-2" role="group" aria-label="Measure">
          {(Object.keys(MEASURES) as Measure[]).map((m) => <button key={m} aria-pressed={measure === m} onClick={() => setMeasure(m)} className={`rounded-md border px-3 py-1.5 text-sm font-medium ${measure === m ? "border-teal-700 bg-teal-700 text-white" : "border-line hover:bg-teal-50"}`}>{MEASURES[m].label}</button>)}
        </div>
        {noRows ? <Callout tone="warn" title="Empty selection">No sales exist for this combination (this is a true zero, not missing data). Widen the filters.</Callout>
          : <OlapChart data={chartData} measure={M.label} format={M.fmt} label={`${M.label} by ${f.grain} for the current filters`} />}
        <p className="mt-3 text-xs text-slate-muted">Distinct invoices are summed only across days and countries, where each invoice appears exactly once. AOV is recomputed from summed sales ÷ summed invoices, never averaged from period AOVs.</p>
      </Card>

      {!noRows && <DataTable dense caption="Aggregated cells for the current selection" cols={[
        { key: "k", label: "Period", render: (c) => `${c.key}${c.complete ? "" : " (partial)"}` }, { key: "s", label: "Sales", align: "right", render: (c) => fmtGbp(c.sales_gbp) },
        { key: "q", label: "Quantity", align: "right", render: (c) => fmtInt(c.quantity) }, { key: "i", label: "Invoices", align: "right", render: (c) => fmtInt(c.invoices) }, { key: "a", label: "AOV", align: "right", render: (c) => (c.aov_gbp == null ? "n/a" : fmtGbp(c.aov_gbp, 2)) }]} rows={cells.slice(0, 400)} />}
    </div>
  );
}
