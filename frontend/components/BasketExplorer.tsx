"use client";
import { useMemo, useState } from "react";
import { Callout } from "@/components/ui";
import SortableTable from "@/components/SortableTable";
import { useJson } from "@/components/useJson";
import { fmtInt, fmtProp } from "@/lib/format";
import type { Basket, BasketRule } from "@/lib/types";

const Items = ({ x }: { x: { code: string; name: string }[] }) => (
  <ul className="space-y-0.5">{x.map((i) => <li key={i.code}><span className="text-navy-950">{i.name || i.code}</span> <span className="font-mono text-[0.7rem] text-slate-muted">{i.code}</span></li>)}</ul>
);
const text = (x: { code: string; name: string }[]) => x.map((i) => `${i.name} ${i.code}`).join(" ");

export default function BasketExplorer() {
  const st = useJson<Basket>("basket.json");
  if (st.status === "loading") return <div role="status" className="h-96 animate-pulse rounded-xl border border-line bg-card" aria-label="Loading rules" />;
  if (st.status === "error") return <Callout tone="warn" title="Data unavailable">The rules file could not be loaded ({st.message}). No substitute values are shown.</Callout>;
  return <Explorer b={st.data} />;
}

function Explorer({ b }: { b: Basket }) {
  const T = b.thresholds;
  const [minSupN, setMinSupN] = useState(T.min_support_baskets);
  const [minConf, setMinConf] = useState(T.min_confidence);
  const [minLift, setMinLift] = useState(1);
  const [len, setLen] = useState<"all" | "2" | "3">("all");
  const [q, setQ] = useState("");
  const N = b.stats.eligible_baskets;
  const isDefault = minSupN === T.min_support_baskets && minConf === T.min_confidence && minLift === 1 && len === "all" && q === "";
  const rows = useMemo(() => {
    const s = q.trim().toLowerCase();
    return b.rules.filter((r) => r.baskets >= minSupN && r.confidence >= minConf - 1e-9 && r.lift >= minLift && (len === "all" || r.len === Number(len)) && (!s || (text(r.a) + " " + text(r.c)).toLowerCase().includes(s)));
  }, [b, minSupN, minConf, minLift, len, q]);
  const lbl = "block text-xs font-semibold text-slate-muted";
  const reset = () => { setMinSupN(T.min_support_baskets); setMinConf(T.min_confidence); setMinLift(1); setLen("all"); setQ(""); };
  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-line bg-card p-4 shadow-[var(--shadow-card)] sm:p-5">
        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1fr_1fr]">
          <label className={lbl}>Search product name or code
            <input className="mt-1 block w-full rounded-lg border border-line-strong px-3 py-2 text-sm text-navy-950" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. TEACUP or 22697" /></label>
          <label className={lbl}>Min. supporting baskets: <span className="num text-navy-950">{fmtInt(minSupN)}</span> <span className="font-normal">({fmtProp(minSupN / N, 2)})</span>
            <input className="mt-2 block w-full accent-teal-700" type="range" min={T.min_support_baskets} max={1000} step={10} value={minSupN} onChange={(e) => setMinSupN(Math.max(T.min_support_baskets, Number(e.target.value)))} /></label>
          <label className={lbl}>Min. confidence: <span className="num text-navy-950">{fmtProp(minConf, 0)}</span>
            <input className="mt-2 block w-full accent-teal-700" type="range" min={T.min_confidence} max={1} step={0.01} value={minConf} onChange={(e) => setMinConf(Number(e.target.value))} /></label>
          <label className={lbl}>Min. lift: <span className="num text-navy-950">{minLift.toFixed(1)}</span>
            <input className="mt-2 block w-full accent-teal-700" type="range" min={1} max={40} step={0.5} value={minLift} onChange={(e) => setMinLift(Number(e.target.value))} /></label>
        </div>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-3">
          <div className="flex flex-wrap items-center gap-3">
            <fieldset className="flex items-center gap-2 text-sm"><legend className="sr-only">Rule size</legend>
              <span className="text-xs font-semibold text-slate-muted">Products per rule</span>
              <div className="flex overflow-hidden rounded-lg border border-line-strong">
                {(["all", "2", "3"] as const).map((v) => <button key={v} type="button" aria-pressed={len === v} onClick={() => setLen(v)} className={`px-3 py-1 text-xs font-medium ${len === v ? "bg-navy-900 text-white" : "bg-card hover:bg-teal-50"}`}>{v === "all" ? "Any" : v}</button>)}
              </div>
            </fieldset>
            <span aria-live="polite" className="text-sm text-navy-900"><b className="num">{fmtInt(rows.length)}</b> of {fmtInt(b.rules.length)} saved rules match</span>
          </div>
          <button type="button" onClick={reset} disabled={isDefault} className="rounded-lg border border-line-strong px-3 py-1.5 text-sm font-medium hover:border-teal-700 disabled:opacity-40">Reset filters</button>
        </div>
        <p className="mt-3 text-xs leading-relaxed text-slate-muted">Filters only narrow the {fmtInt(b.rules.length)} rules that were mined once with FP-Growth (support ≥ {fmtProp(T.min_support, 0)} = {fmtInt(T.min_support_baskets)} baskets, confidence ≥ {fmtProp(T.min_confidence, 0)}). They do not rerun mining, so no setting can reveal rules below those thresholds.</p>
      </div>
      <SortableTable dense pageSize={20} caption="Association rules" initialSort={{ key: "lift", dir: "desc" }}
        empty={<>No saved rule matches these filters. <button type="button" onClick={reset} className="font-medium text-teal-800 underline">Reset filters</button></>}
        cols={[
          { key: "a", label: "If the basket contains", render: (r: BasketRule) => <Items x={r.a} /> },
          { key: "c", label: "it also contains", render: (r: BasketRule) => <Items x={r.c} /> },
          { key: "baskets", label: <span title="Baskets containing all products of the rule">Baskets A∪C</span>, align: "right", sort: (r) => r.baskets, render: (r) => fmtInt(r.baskets) },
          { key: "nA", label: <span title="Baskets containing the antecedent">Baskets A</span>, align: "right", sort: (r) => r.n_antecedent, render: (r) => fmtInt(r.n_antecedent) },
          { key: "support", label: "Support", align: "right", sort: (r) => r.support, render: (r) => fmtProp(r.support, 2) },
          { key: "confidence", label: "Confidence", align: "right", sort: (r) => r.confidence, render: (r) => fmtProp(r.confidence, 1) },
          { key: "lift", label: "Lift", align: "right", sort: (r) => r.lift, render: (r) => r.lift.toFixed(1) }]} rows={rows} />
      <p className="text-xs leading-relaxed text-slate-muted">Basket counts are exact counts from the invoice × product matrix (not reconstructed from rounded support). Support = baskets A∪C ÷ {fmtInt(N)}; confidence = baskets A∪C ÷ baskets A; lift = confidence ÷ (baskets C ÷ {fmtInt(N)}).</p>
    </div>
  );
}
