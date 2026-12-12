import { readData } from "@/lib/data";
import type { Methodology } from "@/lib/types";
import { Badge, Callout, Card, DataTable, PageHeader, Section, Unavailable } from "@/components/ui";
import { assetUrl } from "@/lib/client-data";
import { fmtBytes, fmtDate } from "@/lib/format";

export const metadata = { title: "Methodology & Downloads" };

export default function Page() {
  const m = readData<Methodology>("methodology.json");
  if (!m) return <><PageHeader title="Methodology" lede="Methods, references and downloads." /><Unavailable what="Methodology metadata" /></>;
  const v = m.meta.versions;
  return (
    <>
      <PageHeader title="Methodology and downloads" lede="How each course requirement was met, which algorithms and libraries were used, how to reproduce the results, and where the data came from." />
      <Section title="Requirements and where to find them">
        <DataTable caption="Requirement mapping" cols={[{ key: "c", label: "Component", render: (r) => r.component }, { key: "w", label: "What was done", render: (r) => r.work }, { key: "p", label: "Dashboard page", render: (r) => r.page }, { key: "f", label: "Code", render: (r) => <code className="text-xs">{r.code}</code> }]} rows={m.requirements} />
      </Section>
      <Section title="Downloads">
        <div className="grid gap-4 md:grid-cols-2">
          {m.downloads.map((d) => (
            <Card key={d.label} title={d.label}>
              <div className="mb-2 flex gap-2">{d.status === "draft" && <Badge tone="amber">Draft</Badge>}{d.status === "final" && <Badge>Verified</Badge>}{(d.status === "withheld" || d.status === "unavailable") && <Badge tone="amber">{d.status}</Badge>}</div>
              <p className="text-sm text-slate-muted">{d.note}</p>
              {d.file ? <a className="mt-3 inline-block rounded-md bg-teal-700 px-4 py-2 text-sm font-medium text-white hover:bg-navy-900" href={assetUrl(d.file)} download>Download ({fmtBytes(d.size_bytes)})</a> : <p className="mt-3 text-sm font-medium">Not available</p>}
            </Card>))}
        </div>
        <p className="mt-3 text-xs text-slate-muted">Both files were scanned for e-mail addresses, local file paths and placeholder text before being copied. The PDF was produced by rendering an HTML version of the report with headless Chrome; the DOCX is generated with python-docx and was not rendered through Word.</p>
      </Section>
      <Section title="Contributors">
        <Card><ul className="space-y-2 text-sm leading-relaxed">{m.contributors.map((c) => <li key={c.name}><b>{c.name}</b> — {c.note}</li>)}</ul></Card>
      </Section>
      <Section title="Reproduce">
        <Card><pre className="overflow-x-auto rounded bg-canvas p-3 text-xs leading-relaxed">{m.commands.join("\n")}</pre>
          <p className="mt-3 text-sm text-slate-muted">Refresh workflow: run the pipeline → export dashboard data → build the frontend. The site never runs Python or the full dataset.</p></Card>
      </Section>
      <Section title="Libraries">
        <DataTable dense caption="Libraries and versions" cols={[{ key: "n", label: "Library", render: (r) => r.name }, { key: "v", label: "Version", render: (r) => r.version }, { key: "r", label: "Role", render: (r) => r.role }]} rows={m.libraries} />
        <p className="mt-2 text-xs text-slate-muted">The decision tree is a custom C4.5-style implementation (not scikit-learn CART and not Quinlan&apos;s original C4.5); its deviations are listed on the Classification page. CN2 is Orange&apos;s CN2Learner with equal-frequency discretisation.</p>
      </Section>
      <Section title="Provenance and attribution">
        <Card><p className="text-sm leading-relaxed">{m.provenance.dataset}</p><p className="mt-2 text-sm leading-relaxed text-slate-muted">{m.provenance.retail_context} {m.provenance.licence_note}</p>
          <p className="mt-2 text-xs text-slate-muted">Data SHA-256: <code>{m.meta.data_sha256.slice(0, 16)}…</code> · Source: {m.meta.source_url}</p></Card>
      </Section>
      <Section title="References"><Card><ul className="space-y-2 text-sm leading-relaxed">{m.references.map((r) => <li key={r.topic}><b>{r.topic}:</b> {r.citation}{r.url && <> <a className="text-teal-700 underline" href={r.url} rel="noreferrer">{r.url}</a></>}</li>)}</ul></Card></Section>
      <Section title="Limitations"><Callout tone="warn"><ul className="list-disc space-y-1 pl-5">{m.limitations.map((l) => <li key={l}>{l}</li>)}</ul></Callout></Section>
      <Section title="Build and export metadata">
        <Card><dl className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2">
          <div>Pipeline run: <span className="num">{fmtDate(m.meta.pipeline_run_utc)}</span></div><div>Dashboard export: <span className="num">{fmtDate(m.meta.exported_at_utc)}</span></div>
          <div>Pipeline checks passed: {m.meta.pipeline_checks_passed ? "yes" : "no"}</div><div>Random seed: {m.meta.seed}</div>
          <div>Python {v.python}</div><div>pandas {v.pandas} · scikit-learn {v["scikit-learn"]}</div>
          <div className="sm:col-span-2">Exported files: {m.meta.export_files.join(", ")}</div>
        </dl></Card>
      </Section>
    </>
  );
}
