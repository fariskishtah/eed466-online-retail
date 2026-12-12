import type { ReactNode } from "react";
import Link from "next/link";

/** Page header: eyebrow (where you are), title, one-paragraph purpose, optional "on this page" anchors. */
export function PageHeader({ eyebrow, title, lede, badge, toc }: { eyebrow?: string; title: string; lede: ReactNode; badge?: ReactNode; toc?: { id: string; label: string }[] }) {
  return (
    <header className="mb-10">
      {eyebrow && <p className="mb-2 text-xs font-semibold uppercase tracking-[0.14em] text-teal-700">{eyebrow}</p>}
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-[1.9rem] font-semibold leading-tight tracking-tight text-navy-950 sm:text-[2.15rem]">{title}</h1>
        {badge}
      </div>
      <div className="prose-w mt-3 text-[1.02rem] leading-relaxed text-slate-muted">{lede}</div>
      {toc && toc.length > 0 && (
        <nav aria-label="On this page" className="mt-6 flex flex-wrap items-center gap-2 border-t border-line pt-4">
          <span className="mr-1 text-xs font-semibold uppercase tracking-wide text-slate-muted">On this page</span>
          {toc.map((t) => (
            <a key={t.id} href={`#${t.id}`} className="rounded-full border border-line bg-card px-3 py-1 text-sm text-navy-900 hover:border-teal-700 hover:text-teal-800">{t.label}</a>
          ))}
        </nav>
      )}
    </header>
  );
}

export function Section({ id, title, children, intro, method }: { id?: string; title: string; children: ReactNode; intro?: ReactNode; method?: ReactNode }) {
  return (
    <section id={id} aria-labelledby={id ? `${id}-h` : undefined} className="mb-14 scroll-mt-24">
      <h2 id={id ? `${id}-h` : undefined} className="text-xl font-semibold tracking-tight text-navy-950">{title}</h2>
      {intro && <div className="prose-w mt-1.5 text-sm leading-relaxed text-slate-muted">{intro}</div>}
      <div className="mt-5">{children}</div>
      {method && <MethodNote>{method}</MethodNote>}
    </section>
  );
}

/** Collapsible "how this was computed" note kept next to the result it explains. */
export function MethodNote({ children, title = "How this was computed" }: { children: ReactNode; title?: string }) {
  return (
    <details className="group mt-4 rounded-lg border border-line bg-card/60 px-4 py-3 text-sm">
      <summary className="cursor-pointer font-medium text-teal-800"><span className="chev mr-1.5" aria-hidden>›</span>{title}</summary>
      <div className="prose-w mt-2 space-y-2 leading-relaxed text-navy-900">{children}</div>
    </details>
  );
}

export function Card({ title, children, className = "", note, action }: { title?: ReactNode; children: ReactNode; className?: string; note?: ReactNode; action?: ReactNode }) {
  return (
    <div className={`min-w-0 rounded-xl border border-line bg-card p-5 shadow-[var(--shadow-card)] ${className}`}>
      {(title || action) && (
        <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
          {title && <h3 className="text-[0.95rem] font-semibold text-navy-950">{title}</h3>}
          {action}
        </div>
      )}
      {children}
      {note && <p className="mt-4 border-t border-line pt-3 text-xs leading-relaxed text-slate-muted">{note}</p>}
    </div>
  );
}

export function Stat({ label, value, sub, context, small, tone }: { label: string; value: string; sub?: ReactNode; context?: ReactNode; small?: boolean; tone?: "teal" | "amber" }) {
  const bar = tone === "amber" ? "before:bg-amber-700" : tone === "teal" ? "before:bg-teal-700" : "before:bg-transparent";
  return (
    <div className={`relative min-w-0 overflow-hidden rounded-xl border border-line bg-card p-4 shadow-[var(--shadow-card)] before:absolute before:inset-y-0 before:left-0 before:w-1 ${bar}`}>
      <div className="text-xs font-medium text-slate-muted">{label}</div>
      <div className={`num mt-1 font-semibold tracking-tight text-navy-950 ${small ? "text-lg leading-8" : "text-[1.6rem] leading-9"}`}>{value}</div>
      {context && <div className="mt-1 text-sm text-navy-700">{context}</div>}
      {sub && <div className="mt-2 text-xs leading-snug text-slate-muted">{sub}</div>}
    </div>
  );
}

export function Callout({ tone = "info", title, children }: { tone?: "info" | "warn"; title?: string; children: ReactNode }) {
  const c = tone === "warn" ? "border-amber-700/30 bg-amber-50 before:bg-amber-700" : "border-teal-700/25 bg-teal-50 before:bg-teal-700";
  return (
    <div role="note" className={`relative overflow-hidden rounded-lg border p-4 pl-5 text-sm leading-relaxed before:absolute before:inset-y-0 before:left-0 before:w-1 ${c}`}>
      {title && <div className="mb-1 font-semibold text-navy-950">{title}</div>}
      <div className="text-navy-900">{children}</div>
    </div>
  );
}

export function Badge({ children, tone = "teal" }: { children: ReactNode; tone?: "teal" | "amber" | "navy" | "neutral" }) {
  const c = tone === "amber" ? "bg-amber-100 text-amber-800" : tone === "navy" ? "bg-navy-900 text-white" : tone === "neutral" ? "bg-canvas text-navy-700 ring-1 ring-line" : "bg-teal-100 text-teal-800";
  return <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${c}`}>{children}</span>;
}

export function Unavailable({ what }: { what: string }) {
  return (
    <Callout tone="warn" title="Data unavailable">
      {what} could not be loaded. Run <code className="rounded bg-white px-1">python -m src.export_dashboard</code> and rebuild. No substitute values are shown.
    </Callout>
  );
}

export interface Col<T> { key: string; label: ReactNode; align?: "left" | "right"; render: (row: T) => ReactNode; className?: string }

/** Static table for server components (sorting lives in the client SortableTable). */
export function DataTable<T>({ cols, rows, caption, dense }: { cols: Col<T>[]; rows: T[]; caption: string; dense?: boolean }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-line bg-card shadow-[var(--shadow-card)]">
      <table className={`w-full text-left ${dense ? "text-[0.8rem]" : "text-sm"}`}>
        <caption className="sr-only">{caption}</caption>
        <thead className="border-b border-line-strong bg-canvas/70 text-xs text-slate-muted">
          <tr>{cols.map((c) => <th key={c.key} scope="col" className={`whitespace-nowrap px-3 py-2.5 font-semibold ${c.align === "right" ? "text-right" : ""}`}>{c.label}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((r, i) => (
            <tr key={i} className="align-top hover:bg-teal-50/50">
              {cols.map((c) => <td key={c.key} className={`px-3 py-2 ${c.align === "right" ? "num whitespace-nowrap text-right" : ""} ${c.className ?? ""}`}>{c.render(r)}</td>)}
            </tr>
          ))}
          {rows.length === 0 && <tr><td colSpan={cols.length} className="px-3 py-8 text-center text-slate-muted">No rows to show.</td></tr>}
        </tbody>
      </table>
    </div>
  );
}

export function Def({ term, children }: { term: string; children: ReactNode }) {
  return <div className="grid gap-1 py-2.5 sm:grid-cols-[11rem_1fr] sm:gap-4"><dt className="text-sm font-semibold text-navy-950">{term}</dt><dd className="text-sm leading-relaxed text-navy-900">{children}</dd></div>;
}

export function PageLink({ href, children }: { href: string; children: ReactNode }) {
  return <Link href={href} className="inline-flex items-center gap-1 text-sm font-medium text-teal-800 underline decoration-teal-700/30 underline-offset-4 hover:decoration-teal-700">{children}<span aria-hidden>→</span></Link>;
}

export function Bullets({ items, className = "" }: { items: ReactNode[]; className?: string }) {
  return <ul className={`list-disc space-y-1.5 pl-5 text-sm leading-relaxed marker:text-teal-700 ${className}`}>{items.map((x, i) => <li key={i}>{x}</li>)}</ul>;
}
