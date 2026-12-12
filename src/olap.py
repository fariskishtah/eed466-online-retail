"""Star schema and OLAP cube operations (pandas group-bys; no dense Cartesian cube)."""
from __future__ import annotations
import calendar
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch


def build_star(purchases: pd.DataFrame, desc: pd.DataFrame):
    p = purchases
    d = p.InvoiceDate.dt.normalize().drop_duplicates().sort_values()
    dim_date = pd.DataFrame({"Date": d.to_numpy()})
    dim_date["DateKey"] = dim_date.Date.dt.strftime("%Y%m%d").astype(int)
    dim_date["Year"] = dim_date.Date.dt.year
    dim_date["Quarter"] = dim_date.Date.dt.year.astype(str) + "Q" + dim_date.Date.dt.quarter.astype(str)
    dim_date["Month"] = dim_date.Date.dt.strftime("%Y-%m")
    dim_date["Day"] = dim_date.Date.dt.strftime("%Y-%m-%d")
    dim_date["DayOfWeek"] = dim_date.Date.dt.day_name()
    codes = p[["StockCode", "IsNonMerch"]].drop_duplicates("StockCode").merge(desc[["StockCode", "Description"]], on="StockCode", how="left")
    dim_product = codes.sort_values("StockCode").reset_index(drop=True)
    dim_product.insert(0, "ProductKey", np.arange(1, len(dim_product) + 1))
    dim_product["IsMerchandise"] = ~dim_product.pop("IsNonMerch")
    cust = sorted(p.CustomerID.dropna().unique().tolist())
    dim_customer = pd.DataFrame({"CustomerKey": [0] + list(range(1, len(cust) + 1)),
                                 "CustomerID": [pd.NA] + cust,
                                 "CustomerLabel": ["Unknown (no CustomerID)"] + [str(c) for c in cust]})
    dim_country = pd.DataFrame({"Country": sorted(p.Country.unique())})
    dim_country.insert(0, "CountryKey", np.arange(1, len(dim_country) + 1))
    cmap = dict(zip(dim_customer.CustomerID.dropna().astype(int), dim_customer.CustomerKey[1:]))
    fact = pd.DataFrame({
        "InvoiceNo": p.InvoiceNo.to_numpy(),
        "DateKey": p.InvoiceDate.dt.strftime("%Y%m%d").astype(int).to_numpy(),
        "ProductKey": p.StockCode.map(dict(zip(dim_product.StockCode, dim_product.ProductKey))).to_numpy(),
        "CustomerKey": p.CustomerID.map(lambda v: cmap.get(int(v), 0) if pd.notna(v) else 0).to_numpy(),
        "CountryKey": p.Country.map(dict(zip(dim_country.Country, dim_country.CountryKey))).to_numpy(),
        "Quantity": p.Quantity.to_numpy(), "UnitPrice": p.UnitPrice.to_numpy(), "LineAmount": p.LineAmount.to_numpy(),
    })
    return fact, dim_date, dim_product, dim_customer, dim_country


def flat(fact, dim_date, dim_product, dim_country) -> pd.DataFrame:
    """Join once, keeping only the needed attributes (in-memory; ~0.5M rows)."""
    return (fact.merge(dim_date[["DateKey", "Year", "Quarter", "Month", "Day"]], on="DateKey")
                .merge(dim_product[["ProductKey", "StockCode", "Description", "IsMerchandise"]], on="ProductKey")
                .merge(dim_country[["CountryKey", "Country"]], on="CountryKey"))


def cube(f: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Aggregate at a grain. Distinct invoices are counted PER CELL (not additive across cells);
    AOV = sales / distinct invoices in the same cell (an invoice-level average, not a line average)."""
    g = f.groupby(by, observed=True, sort=True).agg(
        sales_gbp=("LineAmount", "sum"), quantity=("Quantity", "sum"),
        invoices=("InvoiceNo", "nunique"), lines=("InvoiceNo", "size")).reset_index()
    g["aov_gbp"] = g.sales_gbp / g.invoices
    g["avg_line_amount_gbp"] = g.sales_gbp / g.lines
    return g


def month_coverage(dim_date: pd.DataFrame) -> pd.DataFrame:
    lo, hi = dim_date.Date.min(), dim_date.Date.max()
    rows = []
    for m, g in dim_date.groupby("Month"):
        y, mo = map(int, m.split("-"))
        start = pd.Timestamp(y, mo, 1)
        end = pd.Timestamp(y, mo, calendar.monthrange(y, mo)[1])
        covered_days = (min(end, hi) - max(start, lo)).days + 1
        rows.append({"Month": m, "days_in_month": end.day, "calendar_days_covered": covered_days,
                     "trading_days_observed": g.Date.nunique(), "complete_month": bool(lo <= start and hi >= end)})
    return pd.DataFrame(rows)


def olap_examples(f: pd.DataFrame, cfg: dict) -> dict:
    o = cfg["olap"]
    res = {}
    base = cube(f, ["Month", "Country", "StockCode"])
    res["base_cells"] = len(base)
    res["dense_cartesian_cells"] = int(f.Month.nunique() * f.Country.nunique() * f.StockCode.nunique())
    # SLICE: fix Country = Germany (one dimension fixed), view by Quarter
    s = f[f.Country == o["slice_country"]]
    res["slice"] = cube(s, ["Quarter"])
    # DICE: sub-cube on two dimensions (countries and quarters), view Country x Quarter
    dc = f[f.Country.isin(o["dice_countries"]) & f.Quarter.isin(o["dice_quarters"])]
    res["dice"] = cube(dc, ["Country", "Quarter"])
    # ROLL-UP: Month -> Quarter -> Year (time hierarchy), all countries
    res["rollup_month"] = cube(f, ["Month"])
    res["rollup_quarter"] = cube(f, ["Quarter"])
    res["rollup_year"] = cube(f, ["Year"])
    tot = f.groupby(lambda _: "All").agg(sales_gbp=("LineAmount", "sum"), invoices=("InvoiceNo", "nunique"))
    res["rollup_all"] = tot.reset_index(drop=True)
    # DRILL-DOWN: Quarter 2011Q4 -> Month -> Day (November)
    q4 = f[f.Quarter == "2011Q4"]
    res["drill_quarter"] = cube(q4, ["Quarter"])
    res["drill_month"] = cube(q4, ["Month"])
    res["drill_day"] = cube(f[f.Month == "2011-11"], ["Day"]).sort_values("sales_gbp", ascending=False).head(7)
    # Country x Product x Time cube extract (top cells)
    res["top_cells"] = base.sort_values("sales_gbp", ascending=False).head(10)
    return res


def olap_findings(f: pd.DataFrame, cov: pd.DataFrame) -> tuple[dict, dict]:
    """Return (findings dict with numbers, tables dict). All numbers derive from f (positive purchase view)."""
    fd, tb = {}, {}
    total = f.LineAmount.sum()
    fd["total_positive_sales_gbp"] = total
    fd["total_invoices"] = int(f.InvoiceNo.nunique())
    fd["overall_aov_gbp"] = total / fd["total_invoices"]
    by_c = cube(f, ["Country"]).sort_values("sales_gbp", ascending=False)
    by_c["share_pct"] = 100 * by_c.sales_gbp / total
    tb["by_country"] = by_c
    fd["uk_share_pct"] = float(by_c.loc[by_c.Country == "United Kingdom", "share_pct"].iloc[0])
    fd["uk_invoice_share_pct"] = float(100 * by_c.loc[by_c.Country == "United Kingdom", "invoices"].iloc[0] / by_c.invoices.sum())
    non_uk = by_c[(by_c.Country != "United Kingdom") & (by_c.invoices >= 30)].sort_values("aov_gbp", ascending=False)
    tb["aov_non_uk"] = non_uk.head(8)
    uk_aov = float(by_c.loc[by_c.Country == "United Kingdom", "aov_gbp"].iloc[0])
    fd["uk_aov_gbp"] = uk_aov
    fd["non_uk_aov_gbp_pooled"] = float(f[f.Country != "United Kingdom"].LineAmount.sum() / f[f.Country != "United Kingdom"].InvoiceNo.nunique())
    fd["top_non_uk_aov_country"] = non_uk.iloc[0].Country
    fd["top_non_uk_aov_gbp"] = float(non_uk.iloc[0].aov_gbp)
    # monthly (complete months only for comparisons)
    m = cube(f, ["Month"]).merge(cov, on="Month")
    tb["monthly"] = m
    comp = m[m.complete_month]
    peak = comp.loc[comp.sales_gbp.idxmax()]
    fd["peak_complete_month"] = peak.Month
    fd["peak_complete_month_sales_gbp"] = float(peak.sales_gbp)
    fd["median_complete_month_sales_gbp"] = float(comp.sales_gbp.median())
    fd["peak_over_median_ratio"] = float(peak.sales_gbp / comp.sales_gbp.median())
    q4 = comp[comp.Month.isin(["2011-09", "2011-10", "2011-11"])].sales_gbp.sum()
    fd["sep_to_nov_2011_share_of_complete_months_pct"] = float(100 * q4 / comp.sales_gbp.sum())
    inc = m[~m.complete_month]
    fd["incomplete_months"] = inc[["Month", "calendar_days_covered", "days_in_month", "sales_gbp"]].to_dict("records")
    # products (merchandise only)
    mm = f[f.IsMerchandise]
    prod = cube(mm, ["StockCode", "Description"]).sort_values("sales_gbp", ascending=False)
    prod["share_pct"] = 100 * prod.sales_gbp / mm.LineAmount.sum()
    prod["cum_share_pct"] = prod.share_pct.cumsum()
    tb["top_products"] = prod.head(10)
    n_top = max(1, int(round(0.10 * len(prod))))
    fd["merch_products"] = int(len(prod))
    fd["top10pct_products_share_pct"] = float(prod.share_pct.head(n_top).sum())
    fd["merch_sales_gbp"] = float(mm.LineAmount.sum())
    fd["nonmerch_sales_gbp_in_view"] = float(total - mm.LineAmount.sum())
    fd["top_product"] = f"{prod.iloc[0].StockCode} {prod.iloc[0].Description}"
    fd["top_product_sales_gbp"] = float(prod.iloc[0].sales_gbp)
    # weekday pattern
    return fd, tb


def plot_star_schema(path_recorder, name="star_schema"):
    fig, ax = plt.subplots(figsize=(9.5, 6))
    ax.set_xlim(0, 10); ax.set_ylim(0, 7); ax.axis("off")
    def box(x, y, w, h, title, lines, fc):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05", fc=fc, ec="#333", lw=1.2))
        ax.text(x + w / 2, y + h - 0.28, title, ha="center", va="center", fontsize=10.5, fontweight="bold")
        ax.text(x + 0.15, y + h - 0.65, "\n".join(lines), ha="left", va="top", fontsize=8.6, family="monospace")
    box(3.55, 2.5, 2.9, 2.5, "FactSales", ["InvoiceNo (degenerate)", "DateKey  (FK)", "ProductKey (FK)", "CustomerKey (FK)", "CountryKey (FK)", "Quantity", "UnitPrice", "LineAmount = Qty x Price"], "#fde9c9")
    box(0.2, 4.9, 2.9, 1.9, "DimDate", ["DateKey (PK)", "Year > Quarter > Month > Day", "DayOfWeek"], "#d6e8f7")
    box(6.9, 4.9, 2.9, 1.9, "DimProduct", ["ProductKey (PK)", "StockCode, Description", "IsMerchandise"], "#d6e8f7")
    box(0.2, 0.2, 2.9, 1.9, "DimCustomer", ["CustomerKey (PK)", "CustomerID", "key 0 = Unknown member"], "#d6e8f7")
    box(6.9, 0.2, 2.9, 1.9, "DimCountry", ["CountryKey (PK)", "Country (observed)", "(no State/City in data)"], "#d6e8f7")
    for (x1, y1, x2, y2) in [(3.1, 5.6, 4.4, 5.0), (6.9, 5.6, 5.6, 5.0), (3.1, 1.3, 4.4, 2.5), (6.9, 1.3, 5.6, 2.5)]:
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color="#555"))
    ax.set_title("Star schema for the Online Retail positive purchase view", fontsize=11)
    return path_recorder.figure(fig, name, "Star schema (fact and dimension tables).")
