import { readData } from "@/lib/data";
import type { OlapData } from "@/lib/types";
import { Bullets, Card, MethodNote, PageHeader, Section } from "@/components/ui";
import OlapExplorer from "@/components/OlapExplorer";
import { fmtGbp, fmtInt } from "@/lib/format";

export const metadata = { title: "OLAP Explorer" };

export default function Page() {
  const d = readData<OlapData>("olap.json");
  return (
    <>
      <PageHeader eyebrow="Data · Warehouse and OLAP" title="OLAP explorer"
        lede="Slice, dice, roll up and drill down a sales cube with time, country and product dimensions. Every number is recomputed in the browser from exported aggregates (per day × country, and per product × day × country); nothing is simulated."
        toc={[{ id: "explore", label: "Explore the cube" }, { id: "rules", label: "Measure rules" }, { id: "schema", label: "Star schema" }]} />
      <Section id="explore" title="Explore the cube">
        <OlapExplorer />
      </Section>
      {d && (
        <>
          <Section id="rules" title="What the measures can and cannot add up" intro="Distinct invoices are not additive across products, because one invoice usually contains several products.">
            <div className="grid gap-4 lg:grid-cols-2">
              <Card title="Supported selections">
                <Bullets items={[d.scope.all_products, d.scope.single_product, <><b>Not supported:</b> {d.scope.unsupported}</>, d.scope.top_n_reason]} />
              </Card>
              <Card title="Measure definitions">
                <dl className="space-y-2 text-sm">{Object.entries(d.scope.measures).map(([k, v]) => <div key={k}><dt className="font-mono text-xs text-teal-800">{k}</dt><dd className="leading-relaxed">{v}</dd></div>)}</dl>
              </Card>
            </div>
            <MethodNote title="How totals were checked">
              <p>The cube reconciles to the pipeline: sales {fmtGbp(d.totals.sales_gbp)}, {fmtInt(d.totals.quantity)} units and {fmtInt(d.totals.invoices)} distinct invoices. Invoice counts are summed only across days and countries, where each invoice appears exactly once; AOV is recomputed as summed sales ÷ summed invoices, never averaged from period AOVs. The automated checks are in <code>frontend/tests/olap.test.ts</code>.</p>
            </MethodNote>
          </Section>
          <Section id="schema" title="Star schema" intro="One fact table and four dimensions. Customer is kept in the warehouse model, but its identifiers are not published.">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <Card className="lg:col-span-1 border-navy-900/30" title={<>{d.star_schema.fact.name}<span className="block text-xs font-normal text-slate-muted">fact · {fmtInt(d.star_schema.fact.rows)} rows</span></>}>
                <ul className="space-y-0.5 font-mono text-xs">{d.star_schema.fact.columns.map((c) => <li key={c}>{c}</li>)}</ul>
              </Card>
              {d.star_schema.dimensions.map((x) => (
                <Card key={x.name} title={<>{x.name}<span className="block text-xs font-normal text-slate-muted">{fmtInt(x.rows)} rows</span></>}>
                  <p className="mb-2 text-xs text-slate-muted">{x.hierarchy}</p>
                  <ul className="space-y-0.5 font-mono text-xs">{x.columns.map((c) => <li key={c}>{c}</li>)}</ul>
                </Card>))}
            </div>
          </Section>
        </>
      )}
    </>
  );
}
