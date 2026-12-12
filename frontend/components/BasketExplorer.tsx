"use client";
import { useMemo, useState } from "react";
import { Callout, Card, DataTable } from "@/components/ui";
import { useJson } from "@/components/useJson";
import { fmtInt, fmtProp } from "@/lib/format";
import type { Basket, BasketRule } from "@/lib/types";

type SortKey = "lift" | "confidence" | "support" | "baskets";
const items = (x: { code: string; name: string }[]) => x.map((i) => (i.name ? `${i.name} (${i.code})` : i.code)).join(" + ");

export default function BasketExplorer() {
  const st = useJson<Basket>("basket.json");
  if (st.status === "loading") return <p role="status" className="text-sm text-slate-muted">Loading rules…</p>;
  if (st.status === "error") return <Callout tone="warn" title="Data unavailable">The rules file could not be loaded ({st.message}). No substitute values are shown.</Callout>;
  return <Explorer b={st.data} />;
}

function Explorer({ b }: { b: Basket }) {
  const [minSup, setMinSup] = useState(b.thresholds.min_support);
  const [minConf, setMinConf] = useState(b.thresholds.min_confidence);
  const [minLift, setMinLift] = useState(1);
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<SortKey>("lift");
  const [limit, setLimit] = useState(25);
  const rows = useMemo(() => {
    const s = q.trim().toLowerCase();
    return b.rules.filter((r) => r.support >= minSup - 1e-9 && r.confidence >= minConf - 1e-9 && r.lift >= minLift && (!s || (items(r.a) + " " + items(r.c)).toLowerCase().includes(s))).sort((x, y) => y[sort] - x[sort]);
  }, [b, minSup, minConf, minLift, q, sort]);
  const inp = "mt-1 block w-full";
  return (
    <div className="space-y-4">
      <Card title="Filter the exported rules">
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          <label className="text-sm">Minimum support: {fmtProp(minSup, 2)} ({fmtInt(Math.round(minSup * b.stats.eligible_baskets))} baskets)<input className={inp} type="range" min={b.thresholds.min_support} max={0.05} step={0.0005} value={minSup} onChange={(e) => { setMinSup(Number(e.target.value)); setLimit(25); }} /></label>
          <label className="text-sm">Minimum confidence: {fmtProp(minConf, 0)}<input className={inp} type="range" min={b.thresholds.min_confidence} max={1} step={0.01} value={minConf} onChange={(e) => { setMinConf(Number(e.target.value)); setLimit(25); }} /></label>
          <label className="text-sm">Minimum lift: {minLift.toFixed(1)}<input className={inp} type="range" min={1} max={40} step={0.5} value={minLift} onChange={(e) => { setMinLift(Number(e.target.value)); setLimit(25); }} /></label>
          <label className="text-sm">Search product name or code<input className={`${inp} rounded-md border border-line bg-card px-3 py-1.5`} type="search" value={q} onChange={(e) => { setQ(e.target.value); setLimit(25); }} placeholder="e.g. TEACUP" /></label>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
          <label>Sort by <select value={sort} onChange={(e) => setSort(e.target.value as SortKey)} className="ml-1 rounded-md border border-line bg-card px-2 py-1.5"><option value="lift">Lift</option><option value="confidence">Confidence</option><option value="support">Support</option><option value="baskets">Supporting baskets</option></select></label>
          <span aria-live="polite" className="text-slate-muted">{fmtInt(rows.length)} of {fmtInt(b.rules.length)} exported rules match</span>
        </div>
        <p className="mt-3 text-xs leading-relaxed text-slate-muted">These sliders only filter the {fmtInt(b.rules.length)} rules mined at support ≥ {fmtProp(b.thresholds.min_support, 0)} and confidence ≥ {fmtProp(b.thresholds.min_confidence, 0)}. They do not rerun mining, so lowering a threshold below those values cannot reveal new rules.</p>
      </Card>
      <DataTable dense caption="Association rules" cols={[
        { key: "a", label: "If basket contains (antecedent)", render: (r: BasketRule) => items(r.a) },
        { key: "c", label: "Then also contains (consequent)", render: (r: BasketRule) => items(r.c) },
        { key: "s", label: "Support", align: "right", render: (r) => fmtProp(r.support, 2) }, { key: "cf", label: "Confidence", align: "right", render: (r) => fmtProp(r.confidence, 1) },
        { key: "l", label: "Lift", align: "right", render: (r) => r.lift.toFixed(1) }, { key: "n", label: "Baskets", align: "right", render: (r) => fmtInt(r.baskets) }]} rows={rows.slice(0, limit)} />
      {rows.length > limit && <button onClick={() => setLimit(limit + 50)} className="rounded-md border border-line bg-card px-4 py-2 text-sm font-medium text-teal-700 hover:bg-teal-50">Show 50 more</button>}
    </div>
  );
}
