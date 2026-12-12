import type { ReactNode } from "react";

export function PageHeader({ title, lede, badge }: { title: string; lede: string; badge?: ReactNode }) {
  return (
    <header className="mb-8 border-b border-line border-l-4 border-l-teal-700 pb-6 pl-5">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-3xl font-semibold tracking-tight text-navy-950">{title}</h1>
        {badge}
      </div>
      <p className="mt-3 max-w-3xl text-base leading-relaxed text-slate-muted">{lede}</p>
    </header>
  );
}

export function Section({ id, title, children, intro }: { id?: string; title: string; children: ReactNode; intro?: ReactNode }) {
  return (
    <section id={id} className="mb-10 scroll-mt-20">
      <h2 className="mb-1 text-xl font-semibold text-navy-950">{title}</h2>
      {intro && <p className="mb-4 max-w-3xl text-sm leading-relaxed text-slate-muted">{intro}</p>}
      {!intro && <div className="mb-3" />}
      {children}
    </section>
  );
}

export function Card({ title, children, className = "", note }: { title?: string; children: ReactNode; className?: string; note?: ReactNode }) {
  return (
    <div className={`min-w-0 rounded-lg border border-line bg-card p-5 shadow-[0_1px_0_rgba(15,39,66,.04)] ${className}`}>
      {title && <h3 className="mb-3 text-sm font-semibold text-navy-950">{title}</h3>}
      {children}
      {note && <p className="mt-3 text-xs leading-relaxed text-slate-muted">{note}</p>}
    </div>
  );
}

export function Stat({ label, value, sub, small }: { label: string; value: string; sub?: string; small?: boolean }) {
  return (
    <div className="rounded-lg border border-line bg-card p-4">
      <div className="text-xs font-medium uppercase tracking-wide text-slate-muted">{label}</div>
      <div className={`num mt-1 font-semibold text-navy-950 ${small ? "text-lg leading-8" : "text-2xl"}`}>{value}</div>
      {sub && <div className="mt-1 text-xs leading-snug text-slate-muted">{sub}</div>}
    </div>
  );
}

export function Callout({ tone = "info", title, children }: { tone?: "info" | "warn"; title?: string; children: ReactNode }) {
  const c = tone === "warn" ? "border-amber-700/40 bg-amber-50" : "border-teal-700/30 bg-teal-50";
  return (
    <div role="note" className={`rounded-lg border-l-4 p-4 text-sm leading-relaxed ${c} ${tone === "warn" ? "border-l-amber-700" : "border-l-teal-700"}`}>
      {title && <div className="mb-1 font-semibold text-navy-950">{title}</div>}
      <div className="text-navy-900">{children}</div>
    </div>
  );
}

export function Badge({ children, tone = "teal" }: { children: ReactNode; tone?: "teal" | "amber" | "navy" }) {
  const c = tone === "amber" ? "bg-amber-100 text-amber-700" : tone === "navy" ? "bg-navy-900 text-white" : "bg-teal-100 text-teal-700";
  return <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${c}`}>{children}</span>;
}

export function Unavailable({ what }: { what: string }) {
  return (
    <Callout tone="warn" title="Data unavailable">
      {what} could not be loaded. Run <code className="rounded bg-white px-1">python -m src.export_dashboard</code> and rebuild. No substitute values are shown.
    </Callout>
  );
}

export interface Col<T> { key: string; label: string; align?: "left" | "right"; render: (row: T) => ReactNode; sortValue?: (row: T) => number | string }

export function DataTable<T>({ cols, rows, caption, dense }: { cols: Col<T>[]; rows: T[]; caption: string; dense?: boolean }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-card">
      <table className={`w-full min-w-max text-left ${dense ? "text-xs" : "text-sm"}`}>
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-canvas text-xs uppercase tracking-wide text-slate-muted">
          <tr>{cols.map((c) => <th key={c.key} scope="col" className={`px-3 py-2 font-semibold ${c.align === "right" ? "text-right" : ""}`}>{c.label}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((r, i) => (
            <tr key={i} className="align-top odd:bg-white even:bg-canvas/40 hover:bg-teal-50/60">
              {cols.map((c) => <td key={c.key} className={`px-3 py-2 ${c.align === "right" ? "num text-right" : ""}`}>{c.render(r)}</td>)}
            </tr>
          ))}
          {rows.length === 0 && <tr><td colSpan={cols.length} className="px-3 py-6 text-center text-slate-muted">No rows match the current filters.</td></tr>}
        </tbody>
      </table>
    </div>
  );
}

export function Def({ term, children }: { term: string; children: ReactNode }) {
  return <div className="py-2"><dt className="text-sm font-semibold text-navy-950">{term}</dt><dd className="text-sm leading-relaxed text-slate-muted">{children}</dd></div>;
}
