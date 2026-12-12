import { readData } from "@/lib/data";
import type { Overview } from "@/lib/types";
import { Badge, Bullets, Callout, Card, DataTable, PageHeader, PageLink, Section, Stat, Unavailable } from "@/components/ui";
import { CountryBars, MonthlySalesChart, PartialLegend } from "@/components/charts";
import { fmtDate, fmtGbp, fmtInt, fmtPctValue } from "@/lib/format";

export const metadata = { title: "Overview" };

const fmtKpi = (k: Overview["kpis"][number]) => (k.unit === "gbp" ? fmtGbp(k.value, k.id === "aov" ? 2 : 0) : k.unit === "pct" ? fmtPctValue(k.value) : fmtInt(k.value));

const QUESTIONS = [
  { q: "When and where are sales made?", m: "OLAP cube over time, country and product", href: "/olap", page: "OLAP explorer" },
  { q: "Which kinds of customers exist?", m: "RFM features and K-means clustering", href: "/segments", page: "Customer segments" },
  { q: "Who will buy again in the next 60 days?", m: "C4.5-style decision tree and Orange CN2 rules", href: "/classification", page: "Classification" },
  { q: "Which products are bought together?", m: "FP-Growth association rules", href: "/basket", page: "Market basket" },
];
const EVIDENCE: Record<string, [string, string]> = {
  "A UK-centred business": ["/olap", "Country breakdown"], "Autumn peak": ["/olap", "Monthly sales"], "Large export orders": ["/olap", "Country AOV"],
  "Concentrated customer value": ["/segments", "Segment profiles"], "Repeat purchase is predictable above baseline": ["/classification", "Test-set results"],
  "Products come in families": ["/basket", "Rule explorer"],
};

export default function Page() {
  const d = readData<Overview>("overview.json");
  if (!d) return <><PageHeader title="Overview" lede="Historical online retail analysis." /><Unavailable what="Overview data" /></>;
  const [from, to] = d.scope.period.split(" to ");
  const k = Object.fromEntries(d.kpis.map((x) => [x.id, x]));
  const complete = d.monthly.filter((m) => m.complete);
  const peak = complete.reduce((a, b) => (b.sales_gbp > a.sales_gbp ? b : a));
  return (
    <>
      <PageHeader eyebrow="EED466 Database Mining · Term project"
        title="Sales, customers and baskets of a UK online retailer"
        badge={<Badge tone="neutral">Historical · {fmtDate(from)} – {fmtDate(to)}</Badge>}
        lede={<p>{d.objective} The data is the {d.scope.dataset} dataset: {d.scope.granularity}. Every figure on this site was computed offline by the Python pipeline and does not update.</p>}
        toc={[{ id: "study", label: "The study" }, { id: "findings", label: "Key findings" }, { id: "evidence", label: "Evidence" }, { id: "limits", label: "Limitations" }]} />

      <Section id="study" title="What the project studies" intro="Four questions, each answered with a different data-mining method on the same cleaned data.">
        <ol className="grid gap-3 md:grid-cols-2">
          {QUESTIONS.map((x, i) => (
            <li key={x.href} className="flex gap-4 rounded-xl border border-line bg-card p-4 shadow-[var(--shadow-card)]">
              <span aria-hidden className="num flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-navy-900 text-xs font-semibold text-white">{i + 1}</span>
              <div className="min-w-0">
                <div className="font-semibold text-navy-950">{x.q}</div>
                <div className="mt-0.5 text-sm text-slate-muted">{x.m}</div>
                <div className="mt-2"><PageLink href={x.href}>{x.page}</PageLink></div>
              </div>
            </li>
          ))}
        </ol>
      </Section>

      <Section id="findings" title="Key findings" intro="Each finding links to the page with its evidence and method.">
        <div className="grid gap-4 md:grid-cols-2">
          {d.findings.map((f, i) => {
            const ev = EVIDENCE[f.title];
            return (
              <article key={f.title} className="flex flex-col rounded-xl border border-line bg-card p-5 shadow-[var(--shadow-card)]">
                <div className="text-xs font-semibold text-teal-700">Finding {i + 1}</div>
                <h3 className="mt-1 font-semibold text-navy-950">{f.title}</h3>
                <p className="mt-2 grow text-sm leading-relaxed text-navy-900">{f.text}</p>
                {ev && <div className="mt-3 border-t border-line pt-3"><PageLink href={ev[0]}>Evidence: {ev[1]}</PageLink></div>}
              </article>
            );
          })}
        </div>
      </Section>

      <Section id="evidence" title="Evidence: the purchase data at a glance"
        intro="All figures use the positive purchase view (not cancelled, quantity above zero, unit price above zero). They are sales, not profit."
        method={<><p>Sales = Σ quantity × unit price over view B. Average order value = sales ÷ distinct invoices (not the average line amount). Customer counts include identified customers only; 24.9% of lines have no CustomerID.</p></>}>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Stat tone="teal" label="Positive purchase sales" value={fmtKpi(k.sales)} context={`over ${fmtInt(k.invoices.value)} invoices`} sub={k.sales.definition} />
          <Stat tone="teal" label="Average order value" value={fmtKpi(k.aov)} context="sales ÷ distinct invoices" sub={k.aov.definition} />
          <Stat tone="teal" label="UK share of sales" value={fmtKpi(k.uk_share)} context={`${fmtInt(k.countries.value)} countries in total`} sub={k.uk_share.definition} />
          <Stat label="Identified customers" value={fmtKpi(k.customers)} sub={k.customers.definition} />
          <Stat label="Peak complete month" value={fmtGbp(peak.sales_gbp)} context={`${new Date(peak.month + "-01").toLocaleDateString("en-GB", { month: "long", year: "numeric" })}`} sub="Highest-selling month among complete months" />
          <Stat tone="amber" label="December 2011" value="9 of 31 days" sub="The data ends on 9 December 2011, so this month is not comparable with full months." />
        </div>

        <div className="mt-5 grid gap-4 xl:grid-cols-5">
          <Card className="xl:col-span-3" title="Monthly purchase sales (GBP)" action={<PartialLegend />}>
            <MonthlySalesChart data={d.monthly} />
          </Card>
          <Card className="xl:col-span-2" title="Top ten countries by sales">
            <CountryBars data={d.countries} />
          </Card>
        </div>
        <div className="mt-4">
          <DataTable dense caption="Top ten countries: share of sales, invoices and average order value" cols={[
            { key: "c", label: "Country", render: (c) => c.country },
            { key: "s", label: "Sales", align: "right", render: (c) => fmtGbp(c.sales_gbp) },
            { key: "p", label: "Share of sales", align: "right", render: (c) => fmtPctValue(c.share_pct) },
            { key: "i", label: "Invoices", align: "right", render: (c) => fmtInt(c.invoices) },
            { key: "a", label: "AOV", align: "right", render: (c) => fmtGbp(c.aov_gbp) }]} rows={d.countries.slice(0, 10)} />
          <p className="mt-2 text-xs text-slate-muted">Small countries have few invoices, so their AOV is noisy.</p>
        </div>
      </Section>

      <Section id="limits" title="Limitations">
        <Callout tone="warn">
          <Bullets items={d.limitations} />
        </Callout>
        <div className="mt-3"><PageLink href="/methodology">Full methods, report and reproduction steps</PageLink></div>
      </Section>
    </>
  );
}
