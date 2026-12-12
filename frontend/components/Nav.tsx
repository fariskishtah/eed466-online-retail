"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

export const PAGES = [
  { href: "/", label: "Overview", short: "A" },
  { href: "/data-quality", label: "Data Quality", short: "B" },
  { href: "/olap", label: "OLAP Explorer", short: "C" },
  { href: "/segments", label: "Customer Segments", short: "D" },
  { href: "/classification", label: "Classification", short: "E" },
  { href: "/basket", label: "Market Basket", short: "F" },
  { href: "/methodology", label: "Methodology & Downloads", short: "G" },
];

function Links({ onNavigate }: { onNavigate?: () => void }) {
  const path = usePathname() || "/";
  return (
    <ul className="space-y-1">
      {PAGES.map((p) => {
        const active = p.href === "/" ? path === "/" : path.startsWith(p.href);
        return (
          <li key={p.href}>
            <Link href={p.href} onClick={onNavigate} aria-current={active ? "page" : undefined}
              className={`flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium ${active ? "bg-teal-700 text-white" : "text-navy-900 hover:bg-teal-50"}`}>
              <span className={`flex h-6 w-6 items-center justify-center rounded text-xs font-bold ${active ? "bg-white/20" : "bg-canvas text-slate-muted"}`}>{p.short}</span>
              {p.label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

const Brand = () => (
  <div>
    <div className="text-sm font-bold tracking-tight text-navy-950">Online Retail Analysis</div>
    <div className="text-xs text-slate-muted">EED466 · historical data, Dec 2010 – Dec 2011</div>
  </div>
);

export function Sidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 hidden w-64 flex-col border-r border-line bg-card p-4 lg:flex" aria-label="Primary">
      <div className="mb-6 px-1"><Brand /></div>
      <nav aria-label="Sections"><Links /></nav>
      <p className="mt-auto px-1 text-xs leading-relaxed text-slate-muted">Static snapshot of a past analysis. Nothing here is live or updates.</p>
    </aside>
  );
}

export function MobileNav() {
  const [open, setOpen] = useState(false);
  return (
    <div className="sticky top-0 z-30 border-b border-line bg-card lg:hidden">
      <div className="flex items-center justify-between px-4 py-3">
        <Brand />
        <button type="button" aria-expanded={open} aria-controls="mobile-menu" onClick={() => setOpen(!open)}
          className="rounded-md border border-line px-3 py-1.5 text-sm font-medium text-navy-900 hover:bg-teal-50">
          {open ? "Close" : "Menu"}
        </button>
      </div>
      {open && <nav id="mobile-menu" aria-label="Sections" className="border-t border-line p-3"><Links onNavigate={() => setOpen(false)} /></nav>}
    </div>
  );
}
