"use client";
import { KSweepChart, PcaScatter, SEG_COLORS, ShareBars } from "@/components/charts";
import { Callout, Card, DataTable, Def, Section } from "@/components/ui";
import { fmtGbp, fmtInt, fmtMetric, fmtPctValue, fmtProp } from "@/lib/format";
import type { Segments } from "@/lib/types";

export default function SegmentsView({ s }: { s: Segments }) {
  const labels = Object.fromEntries(s.profiles.map((p) => [p.cluster, p.segment_label]));
  const sel = s.selection;
  return (
    <>
      <div className="mb-8 grid gap-3 sm:grid-cols-3">
        {s.profiles.map((p, i) => (
          <div key={p.cluster} className="rounded-xl border border-line bg-card p-4 shadow-[var(--shadow-card)]" style={{ borderTop: `4px solid ${SEG_COLORS[i % 3]}` }}>
            <div className="font-semibold text-navy-950">{p.segment_label}</div>
            <div className="num mt-2 text-2xl font-semibold text-navy-950">{fmtPctValue(p.sales_share_pct)} <span className="text-sm font-normal text-slate-muted">of sales</span></div>
            <div className="mt-1 text-sm text-navy-700">{fmtInt(p.customers)} customers ({fmtPctValue(p.customer_share_pct)})</div>
            <div className="mt-2 text-xs text-slate-muted">Median: {fmtInt(p.recency_median)} days since last purchase · {fmtInt(p.frequency_median)} invoices · {fmtGbp(p.monetary_median)}</div>
          </div>))}
      </div>

      <Section id="profiles" title="Segment size and sales contribution">
        <div className="grid gap-4 xl:grid-cols-[2fr_3fr]">
          <Card title="Share of customers vs share of sales"><ShareBars profiles={s.profiles} /></Card>
          <Card title="Original-scale profile (medians, not standardised)">
            <DataTable dense caption="Segment profiles in original units" cols={[
              { key: "n", label: "Segment", render: (p) => <span className="font-medium">{p.segment_label.replace(" customers", "")}</span> },
              { key: "c", label: "Customers", align: "right", render: (p) => `${fmtInt(p.customers)} (${fmtPctValue(p.customer_share_pct)})` },
              { key: "r", label: "Recency (days)", align: "right", render: (p) => fmtInt(p.recency_median) },
              { key: "f", label: "Invoices", align: "right", render: (p) => fmtInt(p.frequency_median) },
              { key: "m", label: "Spend", align: "right", render: (p) => fmtGbp(p.monetary_median) },
              { key: "t", label: "Share of sales", align: "right", render: (p) => fmtPctValue(p.sales_share_pct) },
            ]} rows={s.profiles} />
            <p className="mt-2 text-xs text-slate-muted">Medians are shown because spend is strongly skewed; means: {s.profiles.map((p) => `${p.segment_label.split(" ")[0]} ${fmtGbp(p.monetary_mean)}`).join(", ")}.</p>
          </Card>
        </div>
      </Section>

      <Section id="choosing-k" title="Choosing k" intro="K-means (20 initialisations, seed 42) was run for every k from 2 to 8 on standardised log RFM. All tested values are shown.">
        <div className="grid gap-4 lg:grid-cols-2">
          <Card title="Silhouette by k" note="Teal dot = highest silhouette; amber dot = k used in this analysis.">
            <KSweepChart data={s.k_sweep} selected={s.k_selected} best={s.k_best_silhouette} />
          </Card>
          <Card title="All tested k">
            <DataTable dense caption="K-means results by k" cols={[
              { key: "k", label: "k", render: (r) => <span className="font-semibold">{r.k}{r.k === s.k_selected ? " (used)" : r.k === s.k_best_silhouette ? " (highest)" : ""}</span> },
              { key: "s", label: "Silhouette", align: "right", render: (r) => fmtMetric(r.silhouette) },
              { key: "i", label: "Inertia", align: "right", render: (r) => fmtInt(r.inertia) },
              { key: "m", label: "Smallest cluster", align: "right", render: (r) => `${fmtInt(r.min_cluster_size)} (${fmtProp(r.min_cluster_share)})` }]} rows={s.k_sweep} />
          </Card>
        </div>
        <div className="mt-4"><Callout tone="warn" title={`k = ${s.k_best_silhouette} has the highest silhouette; k = ${s.k_selected} was chosen for practical use`}>
          {sel.honest_note} Rule applied: {sel.rule}
        </Callout></div>
        <div className="mt-4 grid gap-4 xl:grid-cols-2">
          {[s.k_best_silhouette, s.k_selected].map((kk) => (
            <Card key={kk} title={`k = ${kk}: ${kk === s.k_best_silhouette ? "highest silhouette" : "used in this analysis"}`} note="Medians per cluster; clusters ordered by share of sales.">
              <DataTable dense caption={`Cluster profiles for k = ${kk}`} cols={[
                { key: "c", label: "Cluster", render: (r) => `#${r.i + 1}` },
                { key: "n", label: "Customers", align: "right", render: (r) => `${fmtInt(r.customers)} (${fmtPctValue(r.customer_share_pct)})` },
                { key: "r", label: "Recency", align: "right", render: (r) => `${fmtInt(r.recency_median)} d` },
                { key: "f", label: "Invoices", align: "right", render: (r) => fmtInt(r.frequency_median) },
                { key: "m", label: "Spend", align: "right", render: (r) => fmtGbp(r.monetary_median) },
                { key: "t", label: "Share of sales", align: "right", render: (r) => fmtPctValue(r.sales_share_pct) }]}
                rows={(s.k_comparison[String(kk)] ?? []).map((r, i) => ({ ...r, i }))} />
            </Card>))}
        </div>
      </Section>

      <Section id="pca" title="PCA view (visualisation only)" intro={`${s.pca_variance[0].component} and ${s.pca_variance[1].component} together explain ${fmtProp(s.pca_variance[1].cumulative)} of the variance of the three standardised features.`}>
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2" title="First two principal components" note={s.pca_sample.method}><PcaScatter rows={s.pca_sample.rows} labels={labels} /></Card>
          <Card title="Explained variance">
            <ul className="space-y-3 text-sm">{s.pca_variance.slice(0, 2).map((v) => <li key={v.component}><div className="flex justify-between"><span>{v.component}</span><span className="num">{fmtProp(v.explained_variance_ratio)}</span></div><div className="mt-1 h-2 rounded bg-canvas"><div className="h-2 rounded bg-teal-700" style={{ width: `${v.explained_variance_ratio * 100}%` }} /></div></li>)}</ul>
            <p className="mt-3 text-xs text-slate-muted">With three input features, three components always explain 100%, so only the first two are informative.</p>
          </Card>
        </div>
      </Section>

      <Section id="definitions" title="RFM definitions">
        <Card><dl className="divide-y divide-line">
          <Def term="Recency">{s.definitions.Recency}</Def><Def term="Frequency">{s.definitions.Frequency}</Def><Def term="Monetary">{s.definitions.Monetary}</Def>
          <Def term="Reference date and scope">{s.definitions.reference_date}; {fmtInt(s.definitions.customers)} identified customers ({s.definitions.scope}).</Def>
        </dl></Card>
      </Section>

      <Section id="robustness" title="Notes and robustness">
        <Card><ul className="list-disc space-y-2 pl-5 text-sm leading-relaxed">
          {s.notes.map((n) => <li key={n}>{n}</li>)}
          <li>Removing the top 1% of spenders ({fmtInt(s.sensitivity.sensitivity_customers_removed)} customers) and re-clustering gives a similar partition (adjusted Rand index {fmtMetric(s.sensitivity.sensitivity_ari_without_top1pct_monetary, 2)}).</li>
          <li>Clustering on raw (unscaled, unlogged) RFM is dominated by a few huge spenders: its smallest cluster has only {fmtInt(s.sensitivity.raw_scale_min_cluster_size)} customers, which is why log transformation and standardisation are used.</li>
        </ul></Card>
      </Section>
    </>
  );
}
