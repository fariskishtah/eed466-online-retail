"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

export const GROUPS = [
  { label: "Start", pages: [{ href: "/", label: "Overview", hint: "Question, findings, evidence" }] },
  { label: "Data", pages: [
    { href: "/data-quality", label: "Data quality", hint: "Audit and cleaning" },
    { href: "/olap", label: "OLAP explorer", hint: "Time × country × product" },
  ] },
  { label: "Analyses", pages: [
    { href: "/segments", label: "Customer segments", hint: "RFM and K-means" },
    { href: "/classification", label: "Classification", hint: "C4.5-style and CN2" },
    { href: "/basket", label: "Market basket", hint: "Association rules" },
  ] },
  { label: "Reference", pages: [{ href: "/methodology", label: "Methods & downloads", hint: "Report, slides, reproduction" }] },
];

function Links({ onNavigate }: { onNavigate?: () => void }) {
  const path = usePathname() || "/";
  return (
    <div className="space-y-5">
      {GROUPS.map((g) => (
        <div key={g.label}>
          <div className="mb-1.5 px-3 text-[0.68rem] font-semibold uppercase tracking-[0.14em] text-slate-muted">{g.label}</div>
          <ul className="space-y-0.5">
            {g.pages.map((p) => {
              const active = p.href === "/" ? path === "/" : path.startsWith(p.href);
              return (
                <li key={p.href}>
                  <Link href={p.href} onClick={onNavigate} aria-current={active ? "page" : undefined}
                    className={`relative block rounded-lg px-3 py-2 before:absolute before:inset-y-2 before:left-0 before:w-[3px] before:rounded-full ${active ? "bg-teal-50 before:bg-teal-700" : "before:bg-transparent hover:bg-canvas"}`}>
                    <span className={`block text-sm font-medium ${active ? "text-teal-800" : "text-navy-900"}`}>{p.label}</span>
                    <span className="block text-xs text-slate-muted">{p.hint}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </div>
  );
}

const Brand = () => (
  <Link href="/" className="block rounded-md">
    <div className="text-[0.95rem] font-semibold tracking-tight text-navy-950">Online Retail Analysis</div>
    <div className="text-xs text-slate-muted">EED466 Database Mining · term project</div>
  </Link>
);

const Scope = () => (
  <div className="rounded-lg border border-line bg-canvas/60 p-3 text-xs leading-relaxed text-slate-muted">
    <div className="font-semibold text-navy-900">Historical snapshot</div>
    UCI Online Retail, 1 Dec 2010 – 9 Dec 2011. Results were computed offline; nothing on this site is live.
  </div>
);

export function Sidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 hidden w-64 flex-col gap-6 overflow-y-auto border-r border-line bg-card px-3 py-5 lg:flex" aria-label="Primary">
      <div className="px-3"><Brand /></div>
      <nav aria-label="Sections"><Links /></nav>
      <div className="mt-auto px-1"><Scope /></div>
    </aside>
  );
}

export function MobileNav() {
  const [open, setOpen] = useState(false);
  const btn = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); btn.current?.focus(); } };
    document.addEventListener("keydown", onKey);
    panel.current?.querySelector<HTMLAnchorElement>("a[aria-current], a")?.focus();
    document.body.style.overflow = "hidden";
    return () => { document.removeEventListener("keydown", onKey); document.body.style.overflow = ""; };
  }, [open]);
  return (
    <div className="sticky top-0 z-40 border-b border-line bg-card/95 backdrop-blur lg:hidden">
      <div className="flex items-center justify-between gap-3 px-4 py-3">
        <Brand />
        <button ref={btn} type="button" aria-expanded={open} aria-controls="mobile-menu" onClick={() => setOpen(!open)}
          className="inline-flex items-center gap-2 rounded-lg border border-line px-3 py-1.5 text-sm font-medium text-navy-900 hover:border-teal-700">
          <span aria-hidden className="text-base leading-none">{open ? "✕" : "☰"}</span>{open ? "Close" : "Menu"}
        </button>
      </div>
      {open && (
        <div id="mobile-menu" ref={panel} className="max-h-[calc(100dvh-4rem)] overflow-y-auto border-t border-line px-2 pb-5 pt-4">
          <nav aria-label="Sections"><Links onNavigate={() => setOpen(false)} /></nav>
          <div className="mt-5 px-1"><Scope /></div>
        </div>
      )}
    </div>
  );
}
