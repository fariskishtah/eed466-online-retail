"use client";
import { useMemo, useState, type ReactNode } from "react";

export interface SCol<T> { key: string; label: ReactNode; align?: "left" | "right"; render: (row: T) => ReactNode; sort?: (row: T) => number | string; className?: string }

/** Client table with keyboard-accessible column sorting and pagination. */
export default function SortableTable<T>({ cols, rows, caption, pageSize = 25, initialSort, dense, empty = "No rows match the current filters." }: {
  cols: SCol<T>[]; rows: T[]; caption: string; pageSize?: number; initialSort?: { key: string; dir: "asc" | "desc" }; dense?: boolean; empty?: ReactNode;
}) {
  const [sort, setSort] = useState(initialSort ?? null);
  const [page, setPage] = useState(0);
  const sorted = useMemo(() => {
    if (!sort) return rows;
    const col = cols.find((c) => c.key === sort.key);
    if (!col?.sort) return rows;
    const f = col.sort, m = sort.dir === "asc" ? 1 : -1;
    return [...rows].sort((a, b) => { const x = f(a), y = f(b); return x < y ? -m : x > y ? m : 0; });
  }, [rows, sort, cols]);
  const pages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const p = Math.min(page, pages - 1);
  const view = sorted.slice(p * pageSize, (p + 1) * pageSize);
  const toggle = (k: string) => { setPage(0); setSort((s) => (s && s.key === k ? { key: k, dir: s.dir === "desc" ? "asc" : "desc" } : { key: k, dir: "desc" })); };
  const btn = "rounded-md border border-line bg-card px-3 py-1.5 text-sm font-medium text-navy-900 hover:border-teal-700 disabled:cursor-not-allowed disabled:opacity-40";
  return (
    <div>
      <div className="overflow-x-auto rounded-xl border border-line bg-card shadow-[var(--shadow-card)]">
        <table className={`w-full text-left ${dense ? "text-[0.8rem]" : "text-sm"}`}>
          <caption className="sr-only">{caption}{sort ? `, sorted by ${sort.key} ${sort.dir}ending` : ""}</caption>
          <thead className="border-b border-line-strong bg-canvas/70 text-xs text-slate-muted">
            <tr>
              {cols.map((c) => {
                const active = sort?.key === c.key;
                return (
                  <th key={c.key} scope="col" aria-sort={active ? (sort!.dir === "asc" ? "ascending" : "descending") : undefined} className={`whitespace-nowrap px-3 py-2.5 font-semibold ${c.align === "right" ? "text-right" : ""}`}>
                    {c.sort ? (
                      <button type="button" onClick={() => toggle(c.key)} className={`inline-flex items-center gap-1 rounded px-1 -mx-1 hover:text-teal-800 ${active ? "text-teal-800" : ""}`}>
                        {c.label}<span aria-hidden className="text-[0.7rem]">{active ? (sort!.dir === "asc" ? "▲" : "▼") : "↕"}</span>
                      </button>
                    ) : c.label}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {view.map((r, i) => (
              <tr key={i} className="align-top hover:bg-teal-50/50">
                {cols.map((c) => <td key={c.key} className={`px-3 py-2 ${c.align === "right" ? "num whitespace-nowrap text-right" : ""} ${c.className ?? ""}`}>{c.render(r)}</td>)}
              </tr>
            ))}
            {view.length === 0 && <tr><td colSpan={cols.length} className="px-3 py-8 text-center text-slate-muted">{empty}</td></tr>}
          </tbody>
        </table>
      </div>
      {pages > 1 && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-sm text-slate-muted">
          <span aria-live="polite">Rows {p * pageSize + 1}–{Math.min((p + 1) * pageSize, sorted.length)} of {sorted.length.toLocaleString("en-GB")}</span>
          <div className="flex gap-2">
            <button type="button" className={btn} onClick={() => setPage(p - 1)} disabled={p === 0}>Previous</button>
            <span className="self-center">Page {p + 1} of {pages}</span>
            <button type="button" className={btn} onClick={() => setPage(p + 1)} disabled={p >= pages - 1}>Next</button>
          </div>
        </div>
      )}
    </div>
  );
}
