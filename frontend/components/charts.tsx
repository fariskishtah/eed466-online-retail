"use client";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { fmtGbp, fmtGbpCompact, fmtInt, fmtMetric, fmtMonth, fmtPctValue } from "@/lib/format";
import type { CountryPoint, KSweepRow, MonthPoint, Profile } from "@/lib/types";

export const COLORS = { navy: "#10263f", teal: "#0f766e", amber: "#a84f08", tealLight: "#8ccfc6", grid: "#e6ebf0", axis: "#4b5d70" };
const TT = { contentStyle: { borderRadius: 8, border: "1px solid #dfe5eb", boxShadow: "0 4px 14px rgba(16,38,63,.10)", fontSize: 13, padding: "8px 10px" }, labelStyle: { fontWeight: 600, color: "#0b1d33", marginBottom: 2 }, cursor: { fill: "rgba(15,118,110,0.06)" } };
export const SEG_COLORS = ["#0f766e", "#a84f08", "#10263f"];
const tick = { fontSize: 12, fill: COLORS.axis };

function Frame({ height, children, label }: { height: number; children: React.ReactElement; label: string }) {
  return <div role="img" aria-label={label} style={{ width: "100%", height }}><ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer></div>;
}

export function MonthlySalesChart({ data }: { data: MonthPoint[] }) {
  return (
    <Frame height={300} label="Bar chart of monthly positive purchase sales in GBP, December 2010 to December 2011; December 2011 is partial">
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 8 }}>
        <CartesianGrid stroke={COLORS.grid} vertical={false} />
        <XAxis dataKey="month" tickFormatter={fmtMonth} tick={tick} interval="preserveStartEnd" minTickGap={6} height={32} />
        <YAxis tickFormatter={fmtGbpCompact} tick={tick} width={56} axisLine={false} tickLine={false} />
        <Tooltip {...TT} formatter={(v) => [fmtGbp(Number(v)), "Sales"]} labelFormatter={(m, p) => { const d = p?.[0]?.payload as MonthPoint | undefined; return `${fmtMonth(String(m))}${d && !d.complete ? ` — partial (${d.days_covered} of ${d.days_in_month} days)` : ""}`; }} />
        <Bar dataKey="sales_gbp" name="Sales" radius={[3, 3, 0, 0]}>
          {data.map((d) => <Cell key={d.month} fill={d.complete ? COLORS.teal : COLORS.amber} />)}
        </Bar>
      </BarChart>
    </Frame>
  );
}

export function CountryBars({ data }: { data: CountryPoint[] }) {
  const rows = data.slice(0, 10);
  return (
    <Frame height={320} label="Horizontal bar chart of positive purchase sales by country, top ten">
      <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 16, bottom: 0, left: 8 }}>
        <CartesianGrid stroke={COLORS.grid} horizontal={false} />
        <XAxis type="number" tickFormatter={fmtGbpCompact} tick={tick} />
        <YAxis type="category" dataKey="country" tick={tick} width={120} />
        <Tooltip {...TT} formatter={(v, _n, p) => [`${fmtGbp(Number(v))} (${fmtPctValue((p.payload as CountryPoint).share_pct)})`, "Sales"]} />
        <Bar dataKey="sales_gbp" fill={COLORS.navy} radius={[0, 3, 3, 0]} />
      </BarChart>
    </Frame>
  );
}

export function SimpleBars({ data, xKey, yKey, label, color = COLORS.teal, format = fmtInt, height = 260, xTick }: {
  data: Record<string, string | number | null>[]; xKey: string; yKey: string; label: string; color?: string; format?: (v: number) => string; height?: number; xTick?: (v: string) => string;
}) {
  return (
    <Frame height={height} label={label}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 8 }}>
        <CartesianGrid stroke={COLORS.grid} vertical={false} />
        <XAxis dataKey={xKey} tick={tick} tickFormatter={xTick} />
        <YAxis tick={tick} tickFormatter={(v) => format(Number(v))} width={64} />
        <Tooltip {...TT} formatter={(v) => [format(Number(v)), label]} />
        <Bar dataKey={yKey} fill={color} radius={[3, 3, 0, 0]} />
      </BarChart>
    </Frame>
  );
}

export function KSweepChart({ data, selected, best }: { data: KSweepRow[]; selected: number; best: number }) {
  return (
    <Frame height={280} label={`Line chart of silhouette score for k from 2 to 8; k=${best} is highest, k=${selected} was selected`}>
      <LineChart data={data} margin={{ top: 12, right: 16, bottom: 4, left: 8 }}>
        <CartesianGrid stroke={COLORS.grid} />
        <XAxis dataKey="k" tick={tick} label={{ value: "Number of clusters k", position: "insideBottom", offset: -2, fill: COLORS.axis, fontSize: 12 }} height={44} />
        <YAxis tick={tick} domain={[0, 0.5]} tickFormatter={(v) => fmtMetric(Number(v), 2)} width={48} />
        <Tooltip {...TT} formatter={(v) => [fmtMetric(Number(v)), "Silhouette"]} labelFormatter={(k) => `k = ${k}${Number(k) === best ? " (highest silhouette)" : ""}${Number(k) === selected ? " (selected)" : ""}`} />
        <Line type="monotone" dataKey="silhouette" stroke={COLORS.navy} strokeWidth={2}
          dot={(p: { cx?: number; cy?: number; payload?: KSweepRow; index?: number }) => {
            const k = p.payload?.k; const isSel = k === selected; const isBest = k === best;
            return <circle key={p.index} cx={p.cx} cy={p.cy} r={isSel || isBest ? 7 : 4} fill={isSel ? COLORS.amber : isBest ? COLORS.teal : COLORS.navy} stroke="#fff" strokeWidth={1.5} />;
          }} />
      </LineChart>
    </Frame>
  );
}

export function ShareBars({ profiles }: { profiles: Profile[] }) {
  const data = profiles.map((p) => ({ name: p.segment_label, customers: p.customer_share_pct, sales: p.sales_share_pct }));
  return (
    <Frame height={280} label="Grouped bars comparing each segment's share of customers and share of sales">
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 8 }}>
        <CartesianGrid stroke={COLORS.grid} vertical={false} />
        <XAxis dataKey="name" tick={{ ...tick, fontSize: 11 }} interval={0} tickFormatter={(s: string) => s.replace(" customers", "").replace("Lapsed / low-engagement", "Lapsed / low")} />
        <YAxis tick={tick} tickFormatter={(v) => `${v}%`} width={44} />
        <Tooltip {...TT} formatter={(v, n) => [fmtPctValue(Number(v)), n === "customers" ? "Share of customers" : "Share of sales"]} />
        <Legend formatter={(v) => (v === "customers" ? "Share of customers" : "Share of sales")} />
        <Bar dataKey="customers" fill={COLORS.tealLight} radius={[3, 3, 0, 0]} />
        <Bar dataKey="sales" fill={COLORS.navy} radius={[3, 3, 0, 0]} />
      </BarChart>
    </Frame>
  );
}

export function PcaScatter({ rows, labels }: { rows: [number, number, number][]; labels: Record<number, string> }) {
  const groups = [...new Set(rows.map((r) => r[2]))].sort();
  return (
    <Frame height={360} label="Scatter plot of 1,000 sampled customers on the first two principal components, coloured by segment">
      <ScatterChart margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
        <CartesianGrid stroke={COLORS.grid} />
        <XAxis type="number" dataKey="x" name="PC1" tick={tick} label={{ value: "PC1", position: "insideBottom", offset: -2, fill: COLORS.axis, fontSize: 12 }} height={44} />
        <YAxis type="number" dataKey="y" name="PC2" tick={tick} width={40} />
        <ZAxis range={[22, 22]} />
        <Tooltip {...TT} cursor={{ strokeDasharray: "3 3" }} formatter={(v) => fmtMetric(Number(v), 2)} />
        <Legend />
        {groups.map((g, i) => (
          <Scatter key={g} name={labels[g] ?? `Cluster ${g}`} data={rows.filter((r) => r[2] === g).map((r) => ({ x: r[0], y: r[1] }))} fill={SEG_COLORS[i % 3]} fillOpacity={0.55} />
        ))}
      </ScatterChart>
    </Frame>
  );
}

export function OlapChart({ data, measure, format, label }: { data: { key: string; value: number | null; complete: boolean }[]; measure: string; format: (v: number | null) => string; label: string }) {
  const many = data.length > 40;
  return (
    <Frame height={320} label={label}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 8 }}>
        <CartesianGrid stroke={COLORS.grid} vertical={false} />
        <XAxis dataKey="key" tick={tick} interval={many ? Math.ceil(data.length / 12) : 0} angle={data.length > 8 ? -35 : 0} textAnchor={data.length > 8 ? "end" : "middle"} height={data.length > 8 ? 56 : 30} />
        <YAxis tick={tick} tickFormatter={(v) => format(Number(v))} width={78} axisLine={false} tickLine={false} />
        <Tooltip {...TT} formatter={(v) => [format(v == null ? null : Number(v)), measure]} labelFormatter={(k, p) => `${k}${p?.[0] && !(p[0].payload as { complete: boolean }).complete ? " — partial period" : ""}`} />
        <Bar dataKey="value" radius={[3, 3, 0, 0]}>{data.map((d) => <Cell key={d.key} fill={d.complete ? COLORS.teal : COLORS.amber} />)}</Bar>
      </BarChart>
    </Frame>
  );
}

/** Small inline legend for the teal/amber completeness encoding used by time charts. */
export function PartialLegend() {
  return (
    <div className="flex flex-wrap gap-4 text-xs text-slate-muted">
      <span className="inline-flex items-center gap-1.5"><span aria-hidden className="h-2.5 w-2.5 rounded-sm" style={{ background: COLORS.teal }} />Complete period</span>
      <span className="inline-flex items-center gap-1.5"><span aria-hidden className="h-2.5 w-2.5 rounded-sm" style={{ background: COLORS.amber }} />Partial period (data ends 9 Dec 2011)</span>
    </div>
  );
}
