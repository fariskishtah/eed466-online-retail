"use client";
import { useMemo, useState } from "react";
import SortableTable from "@/components/SortableTable";
import { fmtInt, fmtProp } from "@/lib/format";
import type { Classification, Coverage, RuleRow } from "@/lib/types";

type Algo = "c45" | "cn2";
const cov = (c?: Coverage) => (c ? `${fmtInt(c.raw_coverage)} / ${fmtInt(c.effective_coverage)}` : "n/a");

export default function RuleTable({ c }: { c: Classification }) {
  const [algo, setAlgo] = useState<Algo>("cn2");
  const [simplified, setSimplified] = useState(false);
  const [q, setQ] = useState("");
  const [cls, setCls] = useState<"all" | "0" | "1">("all");
  const all: RuleRow[] = algo === "c45" ? (simplified ? c.c45.rules_simplified : c.c45.rules) : (simplified ? c.cn2.rules_simplified : c.cn2.rules);
  const rows = useMemo(() => all.filter((r) => (cls === "all" || String(r.predicted_class) === cls) && r.rule.toLowerCase().includes(q.trim().toLowerCase())), [all, q, cls]);
  const btn = (on: boolean) => `px-3 py-1.5 text-sm font-medium ${on ? "bg-navy-900 text-white" : "bg-card text-navy-900 hover:bg-teal-50"}`;
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-end gap-3">
        <div role="group" aria-label="Algorithm" className="flex overflow-hidden rounded-lg border border-line-strong">
          <button type="button" className={btn(algo === "c45")} aria-pressed={algo === "c45"} onClick={() => setAlgo("c45")}>C4.5-style</button>
          <button type="button" className={btn(algo === "cn2")} aria-pressed={algo === "cn2"} onClick={() => setAlgo("cn2")}>Orange CN2</button>
        </div>
        <div role="group" aria-label="Rule set" className="flex overflow-hidden rounded-lg border border-line-strong">
          <button type="button" className={btn(!simplified)} aria-pressed={!simplified} onClick={() => setSimplified(false)}>Original</button>
          <button type="button" className={btn(simplified)} aria-pressed={simplified} onClick={() => setSimplified(true)}>Simplified</button>
        </div>
        <label className="text-sm">Predicted class
          <select value={cls} onChange={(e) => setCls(e.target.value as "all" | "0" | "1")} className="ml-2 rounded-lg border border-line-strong bg-card px-2 py-1.5">
            <option value="all">All</option><option value="1">1 – purchase</option><option value="0">0 – no purchase</option>
          </select></label>
        <label className="grow text-sm">Search rules
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. recency_days" className="mt-1 block w-full rounded-lg border border-line-strong bg-card px-3 py-1.5" /></label>
      </div>
      <p className="mb-2 text-sm text-slate-muted" aria-live="polite">Showing {rows.length} of {all.length} rules ({all.reduce((s, r) => s + r.n_conditions, 0)} conditions in total). Rules are an ordered list: the first matching rule decides.</p>
      <SortableTable dense pageSize={15} caption="Rule list with coverage" initialSort={{ key: "o", dir: "asc" }} empty="No rule matches this search." cols={[
        { key: "o", label: "#", align: "right", sort: (r) => r.order, render: (r) => r.order },
        { key: "r", label: "Rule", render: (r) => <><code className="text-xs">{r.rule}</code> <span className={`ml-1 rounded px-1.5 py-0.5 text-[0.68rem] font-semibold ${r.predicted_class === 1 ? "bg-teal-100 text-teal-800" : "bg-canvas text-navy-700 ring-1 ring-line"}`}>{r.predicted_class === 1 ? "1 · purchase" : "0 · no purchase"}</span></> },
        { key: "tr", label: "Train raw / effective", align: "right", render: (r) => cov(r.train_original) },
        { key: "tp", label: "Train effective precision", align: "right", render: (r) => fmtProp(r.train_original?.effective_precision ?? null) },
        { key: "va", label: "Validation eff.", align: "right", render: (r) => fmtInt(r.validation?.effective_coverage) },
        { key: "te", label: "Test eff.", align: "right", sort: (r) => r.test?.effective_coverage ?? -1, render: (r) => fmtInt(r.test?.effective_coverage) },
        { key: "tpr", label: "Test eff. precision", align: "right", sort: (r) => r.test?.effective_precision ?? -1, render: (r) => fmtProp(r.test?.effective_precision ?? null) },
      ]} rows={rows} />
      <p className="mt-2 text-xs leading-relaxed text-slate-muted">Raw coverage counts every customer matching the rule&apos;s conditions, including those already claimed by an earlier rule. Effective coverage counts only customers for whom this rule fires first, so effective coverages add up to the data set size together with the default rule. n/a means no customers reached the rule.</p>
    </div>
  );
}
