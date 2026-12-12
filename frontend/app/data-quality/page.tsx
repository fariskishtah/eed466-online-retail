import { readData } from "@/lib/data";
import type { Quality } from "@/lib/types";
import { Card, Callout, DataTable, Def, PageHeader, Section, Stat, Unavailable } from "@/components/ui";
import { fmtDate, fmtGbp, fmtInt, fmtPctValue } from "@/lib/format";

export const metadata = { title: "Data Quality" };

export default function Page() {
  const q = readData<Quality>("quality.json");
  if (!q) return <><PageHeader title="Data Quality" lede="Raw data audit." /><Unavailable what="Data quality results" /></>;
  const a = q.audit, t = q.totals;
  return (
    <>
      <PageHeader eyebrow="Data · Audit and cleaning" title="Data quality and cleaning" lede="What the raw file contains, what was removed or kept and why, and how the three analysis views relate. Every count below comes from the saved pipeline outputs." toc={[{ id: "raw", label: "Raw file" }, { id: "missing", label: "Missing and duplicates" }, { id: "invalid", label: "Cancellations" }, { id: "flow", label: "Cleaning flow" }, { id: "views", label: "Analysis views" }, { id: "ledger", label: "Sales vs ledger" }]} />

      <Section id="raw" title="Raw file">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Stat label="Rows (invoice lines)" value={fmtInt(q.raw.rows)} sub={`${q.raw.columns} columns`} />
          <Stat small label="Date range" value={`${fmtDate(q.raw.date_min)} – ${fmtDate(q.raw.date_max)}`} sub="first and last invoice timestamp" />
          <Stat label="Invoices / products" value={`${fmtInt(q.raw.invoices)} / ${fmtInt(q.raw.stock_codes)}`} sub="distinct InvoiceNo / StockCode" />
          <Stat label="Customers / countries" value={`${fmtInt(q.raw.customers)} / ${fmtInt(q.raw.countries)}`} sub="distinct CustomerID / Country" />
        </div>
      </Section>

      <Section id="missing" title="Missing values and duplicates">
        <div className="grid gap-4 lg:grid-cols-2">
          <Card title="Missing values by column">
            <ul className="space-y-2">
              {q.missing.map((m) => (
                <li key={m.column} className="text-sm">
                  <div className="flex justify-between"><span>{m.column}</span><span className="num text-slate-muted">{m.missing === 0 ? "none missing" : `${fmtInt(m.missing)} (${fmtPctValue(m.missing_pct)})`}</span></div>
                  <div className="mt-1 h-2 rounded bg-canvas" aria-hidden><div className="h-2 rounded bg-amber-700" style={{ width: `${Math.min(100, m.missing_pct)}%` }} /></div>
                </li>))}
            </ul>
            <p className="mt-3 text-xs text-slate-muted">Missing CustomerID lines stay in sales and basket analysis but cannot enter customer analyses.</p>
          </Card>
          <Card title="Exact duplicates">
            <p className="text-sm leading-relaxed">{fmtInt(a.exact_duplicate_rows)} rows are exact copies (same invoice, product, minute, quantity, price and customer). Removing them changes positive purchase sales by {fmtGbp(q.duplicate_effect.positive_sales_in_duplicates)} ({fmtPctValue(q.duplicate_effect.share_of_positive_sales_pct, 2)}).</p>
            <p className="mt-3 text-xs leading-relaxed text-slate-muted">{q.duplicate_effect.assumption}</p>
          </Card>
        </div>
      </Section>

      <Section id="invalid" title="Cancellations and invalid values" intro="Counts are measured after exact duplicates are removed unless stated.">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Stat label="Cancellation lines" value={fmtInt(a.cancellation_lines)} sub={`${fmtInt(a.cancellation_invoices)} invoices starting with “C” (raw file)`} />
          <Stat label="Negative quantity, not a cancellation" value={fmtInt(a.negative_qty_not_cancellation)} sub="adjustments, damages and similar" />
          <Stat label="Unit price ≤ 0" value={fmtInt(a.unitprice_neg_zero_pos[0] + a.unitprice_neg_zero_pos[1])} sub={`${fmtInt(a.unitprice_neg_zero_pos[1])} zero, ${fmtInt(a.unitprice_neg_zero_pos[0])} negative (raw)`} />
          <Stat label="Non-merchandise lines" value={fmtInt(a.nonmerch_lines)} sub="postage, fees, vouchers (kept in sales, excluded from baskets)" />
        </div>
      </Section>

      <Section id="flow" title="Cleaning flow" intro="Rows remaining after each step, reconciled from the raw file to each analysis view.">
        <DataTable caption="Cleaning flow" cols={[
          { key: "s", label: "Step", render: (r) => r.step },
          { key: "n", label: "Rows / view size", align: "right", render: (r) => fmtInt(r.rows_remaining_or_view_size) },
          { key: "d", label: "Removed", align: "right", render: (r) => (r.rows_removed_at_step ? `−${fmtInt(r.rows_removed_at_step)}` : "—") },
          { key: "r", label: "Reason", render: (r) => <span className="text-slate-muted">{r.reason ?? ""}</span> },
        ]} rows={q.flow} />
      </Section>

      <Section id="views" title="Analysis views" intro="Each analysis uses the view that matches its question.">
        <div className="grid gap-4 md:grid-cols-3">
          {q.view_definitions.map((v) => <Card key={v.id} title={`View ${v.id}: ${v.name}`}><div className="num text-2xl font-semibold text-navy-950">{fmtInt(v.rows)} <span className="text-sm font-normal text-slate-muted">rows</span></div><p className="mt-2 text-sm leading-relaxed text-slate-muted">{v.definition}</p></Card>)}
        </div>
      </Section>

      <Section id="ledger" title="Purchase sales versus the signed ledger" intro="Two different measures. Neither is profit or reconciled accounting revenue.">
        <Card>
          <dl className="divide-y divide-line">
            <Def term={`Positive purchase sales: ${fmtGbp(t.purchase_sales_gbp)}`}>Sum of quantity × price over view B. Used throughout this site.</Def>
            <Def term={`Cancellations: ${fmtGbp(t.cancellation_gbp)}`}>Negative lines on “C” invoices.</Def>
            <Def term={`Other non-positive lines: ${fmtGbp(t.other_nonpositive_gbp)}`}>Negative quantities and non-positive prices that are not cancellations.</Def>
            <Def term={`Signed ledger total: ${fmtGbp(t.ledger_signed_gbp)}`}>Every line after duplicate removal, with signs. {t.reconciles ? "Purchase + cancellations + other lines reconcile to this total within £1." : "Reconciliation failed — see pipeline checks."}</Def>
          </dl>
        </Card>
      </Section>

      <Section title="Non-merchandise codes and outliers">
        <div className="grid gap-4 lg:grid-cols-2">
          <DataTable dense caption="Largest non-merchandise stock codes" cols={[
            { key: "c", label: "Code", render: (r) => r.StockCode }, { key: "d", label: "Description", render: (r) => r.description ?? "—" },
            { key: "l", label: "Lines", align: "right", render: (r) => fmtInt(r.lines) }, { key: "a", label: "Signed £", align: "right", render: (r) => fmtGbp(r.signed_amount) }]} rows={q.nonmerch.slice(0, 8)} />
          <DataTable dense caption="Largest single lines" cols={[
            { key: "c", label: "Product", render: (r) => `${r.StockCode} ${r.Description}` }, { key: "q", label: "Qty", align: "right", render: (r) => fmtInt(r.Quantity) }, { key: "a", label: "Amount", align: "right", render: (r) => fmtGbp(r.LineAmount) }]} rows={q.top_lines.slice(0, 8)} />
        </div>
        <p className="mt-3 text-sm text-slate-muted">Wholesale outliers are retained, not deleted; they are real purchases that inflate means.</p>
      </Section>

      <Section title="Notes"><Callout><ul className="list-disc space-y-1 pl-5">{q.notes.map((n) => <li key={n}>{n}</li>)}</ul></Callout></Section>
    </>
  );
}
