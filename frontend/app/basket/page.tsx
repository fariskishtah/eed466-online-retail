import { readData } from "@/lib/data";
import type { Basket } from "@/lib/types";
import { Callout, Card, DataTable, Def, PageHeader, Section, Stat } from "@/components/ui";
import BasketExplorer from "@/components/BasketExplorer";
import { SimpleBars } from "@/components/charts";
import { fmtInt, fmtProp } from "@/lib/format";

export const metadata = { title: "Market Basket" };

export default function Page() {
  const b = readData<Basket>("basket.json");
  return (
    <>
      <PageHeader eyebrow="Analyses · Association rules" title="Market basket analysis" lede="Which products appear together on the same invoice? Rules were mined once with FP-Growth on all eligible invoices; the explorer filters those saved rules." toc={[{ id: "rules", label: "Rule explorer" }, { id: "reading", label: "Strongest rules" }, { id: "definition", label: "Basket definition" }, { id: "sensitivity", label: "Threshold sensitivity" }]} />
      <Section id="rules" title="Rule explorer" intro="Sort by any measure; search across both sides of a rule."><BasketExplorer /></Section>
      {b && (
        <Section id="definition" title="Basket definition and thresholds" intro="What counts as a basket and an item, and the thresholds used for mining.">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Baskets (denominator)" value={fmtInt(b.stats.eligible_baskets)} sub={`invoices with ≥1 merchandise line; ${fmtInt(b.stats.invoices_dropped_no_merchandise)} dropped`} />
            <Stat label="Distinct products" value={fmtInt(b.stats.distinct_products)} sub="StockCode" />
            <Stat label="Frequent itemsets" value={fmtInt(b.counts.frequent_itemsets)} sub={`support ≥ ${fmtProp(b.thresholds.min_support, 0)} (${fmtInt(b.thresholds.min_support_baskets)} baskets), max length ${b.thresholds.max_itemset_length}`} />
            <Stat label="Rules" value={fmtInt(b.counts.rules)} sub={`confidence ≥ ${fmtProp(b.thresholds.min_confidence, 0)}`} />
          </div>
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <Card><dl className="divide-y divide-line">
              <Def term="Basket">{String(b.definition.basket)}</Def><Def term="Items">{String(b.definition.items)}; {String(b.definition.binary_presence)}.</Def>
              <Def term="Excluded">{String(b.definition.merchandise_only)}</Def><Def term="Denominator">{String(b.definition.denominator)}</Def>
              <Def term="Measures">Support = {b.formulas.support}; confidence = {b.formulas.confidence}; lift = {b.formulas.lift}.</Def>
            </dl></Card>
            <Card title="Basket size distribution"><SimpleBars data={b.basket_sizes.map((r) => ({ size: r.basket_size, baskets: r.baskets }))} xKey="size" yKey="baskets" label="Invoices" height={240} /></Card>
          </div>
        </Section>
      )}
      
      {b && (
        <>
          <Section id="reading" title="Reading the strongest rules">
            <div className="grid gap-3 md:grid-cols-2">{b.interpretations.map((i) => <Card key={i.rule} title={<span className="font-mono text-[0.8rem]">{i.rule}</span>}><p className="text-sm leading-relaxed">{i.text}</p></Card>)}</div>
            <div className="mt-4"><Callout tone="warn" title="Caveats"><ul className="list-disc space-y-1 pl-5">{b.caveats.map((c) => <li key={c}>{c}</li>)}</ul></Callout></div>
          </Section>
          <Section id="sensitivity" title="Support threshold sensitivity" intro="How many itemsets and rules survive at stricter minimum supports.">
            <DataTable dense caption="Threshold sensitivity" cols={[{ key: "s", label: "Minimum support", align: "right", render: (r) => fmtProp(Number(r.min_support), 1) }, { key: "i", label: "Frequent itemsets", align: "right", render: (r) => fmtInt(Number(r.frequent_itemsets)) }, { key: "r", label: "Rules (confidence ≥ 50%)", align: "right", render: (r) => fmtInt(Number(r["rules_conf_ge_0.5"])) }]} rows={b.threshold_counts} />
          </Section>
        </>
      )}
    </>
  );
}
