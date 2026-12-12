/** Consistent number/date formatting (en-GB, GBP). Missing values render as an explicit dash, never as 0. */
const MISSING = "n/a";
const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

export function fmtInt(v: number | null | undefined): string {
  return isNum(v) ? Math.round(v).toLocaleString("en-GB") : MISSING;
}
export function fmtGbp(v: number | null | undefined, decimals = 0): string {
  if (!isNum(v)) return MISSING;
  const s = Math.abs(v).toLocaleString("en-GB", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  return `${v < 0 ? "-" : ""}£${s}`;
}
export function fmtGbpCompact(v: number | null | undefined): string {
  if (!isNum(v)) return MISSING;
  const a = Math.abs(v), sign = v < 0 ? "-" : "";
  if (a >= 1e6) return `${sign}£${(a / 1e6).toFixed(2)}m`;
  if (a >= 1e3) return `${sign}£${(a / 1e3).toFixed(0)}k`;
  return `${sign}£${a.toFixed(0)}`;
}
/** Percentage from a value already in percent units (e.g. 44.27 -> "44.3%"). */
export function fmtPctValue(v: number | null | undefined, decimals = 1): string {
  return isNum(v) ? `${v.toFixed(decimals)}%` : MISSING;
}
/** Percentage from a proportion in [0,1] (e.g. 0.6687 -> "66.9%"). */
export function fmtProp(v: number | null | undefined, decimals = 1): string {
  return isNum(v) ? `${(v * 100).toFixed(decimals)}%` : MISSING;
}
export function fmtMetric(v: number | null | undefined, decimals = 3): string {
  return isNum(v) ? v.toFixed(decimals) : MISSING;
}
/** Signed difference in percentage points from a proportion difference. */
export function fmtPoints(v: number | null | undefined, decimals = 1): string {
  return isNum(v) ? `${v >= 0 ? "+" : "−"}${Math.abs(v * 100).toFixed(decimals)} pts` : MISSING;
}
export function fmtP(v: number | null | undefined): string {
  if (!isNum(v)) return MISSING;
  return v < 0.001 ? `< 0.001` : v.toFixed(3);
}
/** ISO date or datetime -> "9 Dec 2011". */
export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return MISSING;
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso.replace(" ", "T") + (iso.includes("Z") ? "" : "Z"));
  if (Number.isNaN(d.getTime())) return MISSING;
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}
export function fmtMonth(m: string): string {
  const [y, mo] = m.split("-").map(Number);
  return new Date(Date.UTC(y, mo - 1, 1)).toLocaleDateString("en-GB", { month: "short", year: "2-digit", timeZone: "UTC" });
}
export function fmtBytes(n: number | null | undefined): string {
  if (!isNum(n)) return MISSING;
  return n >= 1e6 ? `${(n / 1e6).toFixed(1)} MB` : `${Math.round(n / 1e3)} kB`;
}
