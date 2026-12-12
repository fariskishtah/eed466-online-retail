import { describe, expect, it } from "vitest";
import { fmtGbp, fmtInt, fmtMetric, fmtP, fmtPctValue, fmtPoints, fmtProp, fmtDate } from "@/lib/format";

describe("formatting", () => {
  it("formats GBP, counts and percentages consistently", () => {
    expect(fmtGbp(10642110.8)).toBe("£10,642,111");
    expect(fmtGbp(533.17, 2)).toBe("£533.17");
    expect(fmtGbp(-1250)).toBe("-£1,250");
    expect(fmtInt(524878)).toBe("524,878");
    expect(fmtPctValue(44.287)).toBe("44.3%");
    expect(fmtProp(0.6687)).toBe("66.9%");
    expect(fmtMetric(0.66001)).toBe("0.660");
    expect(fmtPoints(0.0196)).toBe("+2.0 pts");
    expect(fmtPoints(-0.0196)).toBe("−2.0 pts");
    expect(fmtP(6e-6)).toBe("< 0.001");
    expect(fmtDate("2011-12-09")).toBe("9 Dec 2011");
  });
  it("never renders NaN/Infinity and distinguishes zero from missing", () => {
    for (const v of [NaN, Infinity, -Infinity, null, undefined]) {
      for (const f of [fmtGbp, fmtInt, fmtPctValue, fmtProp, fmtMetric, fmtPoints, fmtP]) expect((f as (x: unknown) => string)(v)).toBe("n/a");
    }
    expect(fmtInt(0)).toBe("0");
    expect(fmtGbp(0)).toBe("£0");
  });
});
