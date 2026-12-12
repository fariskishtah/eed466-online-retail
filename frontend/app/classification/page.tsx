import { readData } from "@/lib/data";
import type { Classification, ModelRow } from "@/lib/types";
import { Badge, Callout, Card, DataTable, Def, PageHeader, Section, Stat, Unavailable } from "@/components/ui";
import RuleTable from "@/components/RuleTable";
import { fmtInt, fmtMetric, fmtP, fmtPoints, fmtProp } from "@/lib/format";

export const metadata = { title: "Classification" };

const CLASS_LABEL = { 0: "0 · No purchase", 1: "1 · Purchase" } as const;

function Confusion({ m, title }: { m: ModelRow; title: string }) {
  const cell = "num border border-line px-3 py-2 text-center";
  return (
    <Card title={title}>
      <table className="w-full text-sm">
        <caption className="sr-only">{`Confusion matrix on the test set for ${title}`}</caption>
        <thead><tr><th className="p-1" /><th scope="col" colSpan={2} className="p-1 text-xs font-semibold text-slate-muted">Predicted</th></tr>
          <tr><th className="p-1" /><th scope="col" className="p-1 text-xs">{CLASS_LABEL[0]}</th><th scope="col" className="p-1 text-xs">{CLASS_LABEL[1]}</th></tr></thead>
        <tbody>
          <tr><th scope="row" className="p-1 text-left text-xs">Actual {CLASS_LABEL[0]}</th><td className={`${cell} bg-teal-50`}>{fmtInt(m.tn)}</td><td className={cell}>{fmtInt(m.fp)}</td></tr>
          <tr><th scope="row" className="p-1 text-left text-xs">Actual {CLASS_LABEL[1]}</th><td className={cell}>{fmtInt(m.fn)}</td><td className={`${cell} bg-teal-50`}>{fmtInt(m.tp)}</td></tr>
        </tbody>
      </table>
      <p className="mt-2 text-xs text-slate-muted">Recall of class 1: {fmtProp(m.recall_pos)} · precision of class 1: {fmtProp(m.precision_pos)}</p>
    </Card>
  );
}

export default function Page() {
  const c = readData<Classification>("classification.json");
  if (!c) return <><PageHeader title="Classification" lede="Repeat-purchase models." /><Unavailable what="Classification results" /></>;
  const t = c.target, cb = c.class_balance, sg = c.significance;
  const test = (kind: ModelRow["kind"], model?: string) => c.models.filter((m) => m.split === "test" && m.kind === kind && (!model || m.model === model));
  const base = test("baseline")[0], c45 = test("selected", "C4.5-style")[0], cn2 = test("selected", "CN2 (Orange)")[0];
  const group = (kind: ModelRow["kind"], title: string, note: string) => (
    <Card title={title} note={note}>
      <DataTable dense caption={title} cols={[
        { key: "m", label: "Model", render: (m) => m.model }, { key: "v", label: "Variant", render: (m) => <span className="text-slate-muted">{m.variant}</span> },
        { key: "s", label: "Split", render: (m) => m.split },
        { key: "a", label: "Accuracy", align: "right", render: (m) => fmtMetric(m.accuracy) }, { key: "f", label: "Macro-F1", align: "right", render: (m) => fmtMetric(m.macro_f1) },
        { key: "b", label: "Balanced acc.", align: "right", render: (m) => fmtMetric(m.balanced_accuracy) },
        { key: "r", label: "Rules / conditions", align: "right", render: (m) => (m.n_rules ? `${m.n_rules} / ${m.total_conditions}` : "—") }]}
        rows={c.models.filter((m) => m.kind === kind)} />
    </Card>);
  return (
    <>
      <PageHeader eyebrow="Analyses · Rule-based classification" title="Repeat-purchase classification" badge={<Badge tone="amber">Fixed historical cutoff</Badge>}
        toc={[{ id: "results", label: "Test results" }, { id: "target", label: "Target and leakage" }, { id: "classes", label: "Classes and splits" }, { id: "variants", label: "All variants" }, { id: "rules", label: "Rules" }, { id: "algorithms", label: "Algorithms" }]}
        lede="Can rule models predict which existing customers buy again in the following 60 days? The target, split sizes, metrics, confusion matrices and every learned rule are shown below. There is no live prediction: models were trained offline on historical data." />

      <Section id="results" title="Test-set results" intro={`Held-out test customers (n = ${fmtInt(sg.n_test)}). Models: ${c.c45.label}; ${c.cn2.label}.`}>
        <div className="grid gap-4 sm:grid-cols-3">
          <Stat label="Majority baseline · test accuracy" value={fmtProp(base.accuracy)} context={`macro-F1 ${fmtMetric(base.macro_f1)}`} sub="Always predicts class 0 (no purchase)" />
          <Stat tone="teal" label="C4.5-style · test accuracy" value={fmtProp(c45.accuracy)} context={`macro-F1 ${fmtMetric(c45.macro_f1)}`} sub={`${fmtPoints(sg.c45_minus_baseline.accuracy_diff)} vs baseline (95% CI ${fmtPoints(sg.c45_minus_baseline.accuracy_diff_ci95[0])} to ${fmtPoints(sg.c45_minus_baseline.accuracy_diff_ci95[1])})`} />
          <Stat tone="teal" label="Orange CN2 · test accuracy" value={fmtProp(cn2.accuracy)} context={`macro-F1 ${fmtMetric(cn2.macro_f1)}`} sub={`${fmtPoints(sg.cn2_minus_baseline.accuracy_diff)} vs baseline (95% CI ${fmtPoints(sg.cn2_minus_baseline.accuracy_diff_ci95[0])} to ${fmtPoints(sg.cn2_minus_baseline.accuracy_diff_ci95[1])})`} />
        </div>
        <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          <Confusion m={base} title="Majority baseline" /><Confusion m={c45} title="C4.5-style" /><Confusion m={cn2} title="Orange CN2" />
        </div>
        <div className="mt-4"><Card title="How much is this difference worth?" note={`Post-hoc, not used for model selection. ${sg.method}. Uncertainty from this fixed test set does not capture variation from retraining or from different historical cutoffs: the bootstrap resamples test customers only and the models are not refitted.`}>
          <DataTable dense caption="Paired differences on the test set" cols={[
            { key: "c", label: "Comparison", render: (r) => r.label }, { key: "a", label: "Accuracy difference (95% interval)", align: "right", render: (r) => `${fmtPoints(r.d.accuracy_diff)} (${fmtPoints(r.d.accuracy_diff_ci95[0])} to ${fmtPoints(r.d.accuracy_diff_ci95[1])})` },
            { key: "f", label: "Macro-F1 difference", align: "right", render: (r) => fmtPoints(r.d.macro_f1_diff) }, { key: "p", label: "McNemar p", align: "right", render: (r) => fmtP(r.d.p_value_exact_mcnemar) }]}
            rows={[{ label: "C4.5-style vs majority baseline", d: sg.c45_minus_baseline }, { label: "CN2 vs majority baseline", d: sg.cn2_minus_baseline }, { label: "C4.5-style vs CN2", d: sg.c45_minus_cn2 }]} />
          <p className="mt-3 text-sm leading-relaxed">Both models beat the baseline by a margin whose interval excludes zero. The C4.5-style versus CN2 gap is much smaller and its interval includes zero. No statistically significant difference was detected between C4.5-style and CN2 on this held-out test set; this does not show that the two are equivalent.</p>
        </Card></div>
      </Section>

      <Section id="target" title="Target definition and leakage safeguards">
        <div className="grid gap-4 lg:grid-cols-2">
          <Card><dl className="divide-y divide-line">
            <Def term="Question">{t.question}</Def>
            <Def term="Class 1 (positive)">{cb.positive_meaning}.</Def><Def term="Class 0">No positive purchase in the outcome window.</Def>
            <Def term="Cutoff">{t.cutoff}</Def><Def term="Outcome window">{t.outcome_window}</Def>
            <Def term="Eligible customers">{fmtInt(t.eligible)} customers purchased before the cutoff. {fmtInt(t.not_eligible_new_customers)} customers first bought during the outcome window and are not eligible.</Def>
          </dl></Card>
          <Card title="Features and safeguards">
            <p className="text-sm"><b>Predictors:</b> <code className="text-xs">{t.features.join(", ")}</code></p>
            <p className="mt-2 text-sm"><b>Never used:</b> {t.never_used.join("; ")}.</p>
            <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-muted">{c.safeguards.map((s) => <li key={s}>{s}</li>)}</ul>
          </Card>
        </div>
        <div className="mt-4"><Callout title="Timeline">Features use purchases up to the end of 31 Aug 2011 → label looks at 1 Sep – 30 Oct 2011 → the dataset ends 9 Dec 2011, so the outcome window is fully observed.</Callout></div>
      </Section>

      <Section id="classes" title="Class distribution and splits" intro={`Class 1 (purchase) is ${fmtProp(cb.class1_pct / 100)} of eligible customers (${fmtInt(cb.class1_count)} of ${fmtInt(t.eligible)}); class 0 (no purchase) is ${fmtProp(cb.class0_pct / 100)} (${fmtInt(cb.class0_count)}). Class 0 is the majority class.`}>
        <div className="grid gap-4 lg:grid-cols-2">
          <DataTable caption="Class counts by split" cols={[
            { key: "s", label: "Split", render: (r) => <span className="capitalize">{r.split}</span> }, { key: "n", label: "Customers", align: "right", render: (r) => fmtInt(r.customers) },
            { key: "0", label: "Class 0 · No purchase", align: "right", render: (r) => `${fmtInt(r.class0_no_purchase)} (${fmtProp(r.class0_pct / 100)})` },
            { key: "1", label: "Class 1 · Purchase", align: "right", render: (r) => `${fmtInt(r.class1_purchase)} (${fmtProp(r.class1_pct / 100)})` }]} rows={c.splits} />
          <Card title="Imbalance check">
            <p className="text-sm leading-relaxed">Criterion fixed beforehand: imbalance is meaningful when the minority class is below 35%. The minority (class 1) is {fmtProp(c.imbalance.minority_share)}, ratio {c.imbalance.majority_to_minority_ratio.toFixed(2)}:1, so <b>no imbalance treatment was applied</b>. Training-only oversampling ({fmtInt(c.oversampling.train_original_counts[1])} → {fmtInt(c.oversampling.train_oversampled_counts[1])} class-1 customers) was run only as a sensitivity check and was not selected.</p>
          </Card>
        </div>
        <p className="mt-2 text-xs text-slate-muted">Stratified 60/20/20 split by customer, seed 42. The test set is used once, after all choices are locked.</p>
      </Section>

      <Section id="variants" title="All variants, kept separate" intro="Original models are the primary result. Simplified rules and the oversampling sensitivity check are reported separately and are not mixed into the headline numbers.">
        <div className="space-y-4">
          {group("selected", "Original selected models", "Trained on the original training data with settings tuned on validation.")}
          {group("simplified", "After rule simplification", "Conditions removed when validation macro-F1 changed by at most 0.005. Rule order unchanged.")}
          {group("sensitivity", "Sensitivity: training-only oversampling", "Not selected: imbalance was not meaningful and validation macro-F1 did not improve by more than 0.01.")}
        </div>
      </Section>

      <Section id="rules" title="Rules" intro="Search and filter the exact rules learned on the training split.">
        <Card><RuleTable c={c} /></Card>
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <Card title="Rule simplification" note={c.simplification.criterion}>
            <p className="text-sm leading-relaxed">C4.5-style: {c.simplification.summary.c45.n_rules} rules, {c.c45.rules.reduce((s, r) => s + r.n_conditions, 0)} → {c.simplification.summary.c45.total_conditions} conditions. CN2: {c.simplification.summary.cn2.n_rules} rules, {c.cn2.rules.reduce((s, r) => s + r.n_conditions, 0)} → {c.simplification.summary.cn2.total_conditions} conditions.</p>
          </Card>
          <Card title="Raw versus effective coverage"><p className="text-sm leading-relaxed">In an ordered rule list a customer can satisfy several rules, but only the first one decides. Raw coverage ignores this; effective coverage is what the model actually uses and is what the confusion matrices reflect.</p></Card>
        </div>
      </Section>

      <Section id="algorithms" title="Algorithm details and deviations">
        <div className="grid gap-4 lg:grid-cols-2">
          <Card title={c.c45.label}>
            <p className="text-sm">Settings: min leaf {c.c45.settings.min_leaf}, max depth {c.c45.settings.max_depth}. Tree: {c.c45.leaves} leaves, depth {c.c45.depth}.</p>
            <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-muted">{c.c45.deviations.map((d) => <li key={d}>{d}</li>)}</ul>
            <details className="mt-3"><summary className="cursor-pointer text-sm font-medium text-teal-700">Show tree structure</summary><pre className="mt-2 max-h-96 overflow-auto rounded bg-canvas p-3 text-xs">{c.c45.tree}</pre></details>
          </Card>
          <Card title={c.cn2.label}>
            <p className="text-sm">Settings: minimum cover {c.cn2.settings.min_cover}, maximum rule length {c.cn2.settings.max_rule_length}, beam width {c.cn2.settings.beam_width}, quality measure {String(c.cn2.settings.quality)}, significance α = {c.cn2.settings.alpha}.</p>
            <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-muted">{c.cn2.preprocessing.map((d) => <li key={d}>{d}</li>)}</ul>
            <details className="mt-3"><summary className="cursor-pointer text-sm font-medium text-teal-700">Show discretisation bin edges</summary>
              <ul className="mt-2 space-y-1 text-xs">{Object.entries(c.cn2.bin_edges).map(([k, v]) => <li key={k}><code>{k}</code>: {v.join(" | ")}</li>)}</ul></details>
          </Card>
        </div>
      </Section>

      <Section title="Limitations"><Card><ul className="list-disc space-y-2 pl-5 text-sm leading-relaxed">{c.limitations.map((l) => <li key={l}>{l}</li>)}</ul></Card></Section>
    </>
  );
}
