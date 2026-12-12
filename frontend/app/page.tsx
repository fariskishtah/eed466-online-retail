import Link from "next/link";
import { readData } from "@/lib/data";
import type { Overview } from "@/lib/types";
import { Badge, Callout, Card, PageHeader, Section, Stat, Unavailable } from "@/components/ui";
import { CountryBars, MonthlySalesChart } from "@/components/charts";
import { fmtDate, fmtGbp, fmtInt, fmtPctValue } from "@/lib/format";

export const metadata = { title: "Overview" };

const fmtKpi = (k: Overview["kpis"][number]) => (k.unit === "gbp" ? fmtGbp(k.value, k.id === "aov" ? 2 : 0) : k.unit === "pct" ? fmtPctValue(k.value) : fmtInt(k.value));

export default function Page() {
  const d = readData<Overview>("overview.json");
  if (!d) return <><PageHeader title="Overview" lede="Historical online retail analysis." /><Unavailable what="Overview data" /></>;
  const [from, to] = d.scope.period.split(" to ");
  return (
    <>
      <PageHeader title="Online retail sales, customers and baskets" badge={<Badge tone="navy">Historical · 2010–2011</Badge>}
        lede={`${d.objective} This is a static analysis of ${d.scope.dataset} covering ${fmtDate(from)} to ${fmtDate(to)}. All numbers were computed offline by the Python pipeline and are not updated.`} />

      <Section title="Verified key figures" intro="Each figure is computed from the positive purchase view (not cancelled, quantity above zero, price above zero). Definitions are under each value.">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {d.kpis.map((k) => <Stat key={k.id} label={k.label} value={fmtKpi(k)} sub={k.definition} />)}
        </div>
      </Section>

      <Section title="Monthly purchase sales" intro="Positive purchase sales per calendar month in GBP. The final month is highlighted because the data stops on 9 December 2011.">
        <Card note="Purchase sales exclude cancellations and are not profit. Amber = partial month.">
          <MonthlySalesChart data={d.monthly} />
        </Card>
        <div className="mt-3"><Callout tone="warn" title="Partial month">December 2011 contains only 9 of 31 calendar days, so it must not be compared with full months.</Callout></div>
      </Section>

      <Section title="Country contribution" intro="Top ten countries by share of positive purchase sales.">
        <div className="grid gap-4 lg:grid-cols-2">
          <Card title="Sales by country"><CountryBars data={d.countries} /></Card>
          <Card title="Share and average order value">
            <div className="overflow-x-auto"><table className="w-full text-sm">
              <caption className="sr-only">Country share of sales and average order value</caption>
              <thead className="text-left text-xs uppercase text-slate-muted"><tr><th className="py-1">Country</th><th className="py-1 text-right">Share</th><th className="py-1 text-right">Invoices</th><th className="py-1 text-right">AOV</th></tr></thead>
              <tbody className="divide-y divide-line">
                {d.countries.slice(0, 10).map((c) => <tr key={c.country}><td className="py-1.5">{c.country}</td><td className="num py-1.5 text-right">{fmtPctValue(c.share_pct)}</td><td className="num py-1.5 text-right">{fmtInt(c.invoices)}</td><td className="num py-1.5 text-right">{fmtGbp(c.aov_gbp)}</td></tr>)}
              </tbody></table></div>
            <p className="mt-3 text-xs text-slate-muted">AOV = sales ÷ distinct invoices. Small countries have few invoices, so their AOV is noisy.</p>
          </Card>
        </div>
      </Section>

      <Section title="Integrated findings">
        <div className="grid gap-4 md:grid-cols-2">
          {d.findings.map((f) => <Card key={f.title} title={f.title}><p className="text-sm leading-relaxed text-navy-900">{f.text}</p></Card>)}
        </div>
      </Section>

      <Section title="Limitations to keep in mind">
        <Card><ul className="list-disc space-y-2 pl-5 text-sm leading-relaxed text-navy-900">{d.limitations.map((l) => <li key={l}>{l}</li>)}</ul></Card>
      </Section>

      <Section title="Explore the analysis">
        <div className="flex flex-wrap gap-3 text-sm font-medium">
          {[["/data-quality", "How the data was cleaned"], ["/olap", "Explore sales by time, country, product"], ["/segments", "Customer segments"], ["/classification", "Repeat-purchase models"], ["/basket", "Products bought together"], ["/methodology", "Methods and downloads"]].map(([h, l]) =>
            <Link key={h} href={h} className="rounded-md border border-line bg-card px-4 py-2 text-teal-700 hover:border-teal-700 hover:bg-teal-50">{l} →</Link>)}
        </div>
      </Section>
    </>
  );
}
