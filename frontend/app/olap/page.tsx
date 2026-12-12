import { readData } from "@/lib/data";
import type { OlapData } from "@/lib/types";
import { Callout, Card, PageHeader, Section } from "@/components/ui";
import OlapExplorer from "@/components/OlapExplorer";
import { fmtGbp, fmtInt } from "@/lib/format";

export const metadata = { title: "OLAP Explorer" };

export default function Page() {
  const d = readData<OlapData>("olap.json");
  return (
    <>
      <PageHeader title="OLAP explorer" lede="Slice, dice, roll up and drill down the sales cube. The explorer recalculates from exported aggregates (sales, quantity and distinct invoices per day × country, and per product × day × country); nothing is simulated." />
      <Section title="Explore the cube"><OlapExplorer /></Section>
      {d && (
        <>
          <Section title="Star schema" intro="The cube is modelled as one fact table and four dimensions. Customer is kept in the warehouse model but its identifiers are not published.">
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              <Card title={`${d.star_schema.fact.name} (${fmtInt(d.star_schema.fact.rows)} rows)`}><ul className="list-disc pl-5 text-sm leading-relaxed">{d.star_schema.fact.columns.map((c) => <li key={c}>{c}</li>)}</ul></Card>
              {d.star_schema.dimensions.map((x) => <Card key={x.name} title={`${x.name} (${fmtInt(x.rows)} rows)`}><p className="text-sm text-slate-muted">Hierarchy: {x.hierarchy}</p><ul className="mt-2 list-disc pl-5 text-sm leading-relaxed">{x.columns.map((c) => <li key={c}>{c}</li>)}</ul></Card>)}
            </div>
          </Section>
          <Section title="Scope and measure definitions">
            <Card>
              <ul className="list-disc space-y-2 pl-5 text-sm leading-relaxed">
                <li>{d.scope.all_products}</li><li>{d.scope.single_product}</li><li><b>Not supported:</b> {d.scope.unsupported}</li>
                {Object.entries(d.scope.measures).map(([k, v]) => <li key={k}><b>{k}:</b> {v}</li>)}
              </ul>
              <p className="mt-3 text-xs text-slate-muted">Totals reconcile to the pipeline: cube sales {fmtGbp(d.totals.sales_gbp)}, {fmtInt(d.totals.invoices)} invoices. Single-product cubes cover merchandise only; non-merchandise lines (postage, fees) appear only under “All products”.</p>
            </Card>
            <div className="mt-4"><Callout tone="warn" title="December 2011 is incomplete">The data ends on 9 December 2011 (9 of 31 days). Month, quarter and year totals that include it are flagged as partial.</Callout></div>
          </Section>
        </>
      )}
    </>
  );
}
