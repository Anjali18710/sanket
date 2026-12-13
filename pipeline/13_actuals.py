r"""
Step 13 - Turn MOSPI downloads into 'actual' values comparable with forecasts.

Plain words:
 * CPI: RBI forecasts quarterly inflation = the average of the 3 monthly
   year-on-year inflation rates in that quarter (H = 6 months, FY = 12 months).
   We compute exactly that from MOSPI's monthly CPI-Combined inflation.
   Series: old base 2012=100 for months up to Dec 2025, new base 2024=100 after.
 * GDP: growth = real GDP this period / same period last year - 1, computed from
   constant-price levels. Old base (2011-12) for periods up to 2024-25,
   new base (2022-23) from 2025-26 (RBI switched to it in Feb 2026).
 * GDP revisions: MOSPI revises each year's GDP several times. We measure how
   much the level changed from the first to the latest estimate.

Outputs: data/processed/cpi_monthly.csv, actuals.csv, gdp_revisions.csv
"""
import json

import pandas as pd

from common import RAW, PROCESSED, get_logger

log = get_logger("13_actuals")
A = RAW / "actuals"
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July",
                                      "August", "September", "October", "November", "December"], 1)}
REVISION_ORDER = ["First Advance Estimates", "Second Advance Estimates", "Provisional Estimates",
                  "First Revised Estimates", "Second Revised Estimates", "Third Revised Estimates",
                  "Final Estimates", "Additional Revision"]


def load(name):
    p = A / f"{name}.json"
    return pd.DataFrame(json.loads(p.read_text(encoding="utf-8"))) if p.exists() else pd.DataFrame()


def fy_quarter(ts):
    y, m = ts.year, ts.month
    start = y if m >= 4 else y - 1
    fy = f"{start}-{str(start + 1)[2:]}"
    q = {4: "Q1", 5: "Q1", 6: "Q1", 7: "Q2", 8: "Q2", 9: "Q2", 10: "Q3", 11: "Q3", 12: "Q3",
         1: "Q4", 2: "Q4", 3: "Q4"}[m]
    return fy, q


def cpi_monthly():
    old = load("cpi_2012").assign(series="2012=100")
    new = load("cpi_2024_current").assign(series="2024=100")
    df = pd.concat([old, new])
    df["month"] = pd.to_datetime(dict(year=df.year.astype(int), month=df.month.map(MONTHS), day=1))
    df["inflation"] = pd.to_numeric(df.inflation, errors="coerce")
    df["index"] = pd.to_numeric(df["index"], errors="coerce")
    # MOSPI left y-o-y inflation blank for a few months (e.g. Apr-May 2020, COVID);
    # fill those from the index: index / index 12 months earlier - 1
    df = df.sort_values(["series", "month"])
    prev = df.groupby("series")["index"].shift(12)
    same_gap = df.groupby("series")["month"].shift(12) == df.month - pd.DateOffset(years=1)
    calc = ((df["index"] / prev - 1) * 100).round(2).where(same_gap)
    df["inflation_source"] = df.inflation.notna().map({True: "MOSPI", False: "computed from index"})
    df["inflation"] = df.inflation.fillna(calc)
    df = df.dropna(subset=["inflation"])
    # prefer the old series up to Dec 2025, new series afterwards
    df["keep"] = ((df.series == "2012=100") & (df.month <= "2025-12-01")) | \
                 ((df.series == "2024=100") & (df.month >= "2026-01-01"))
    out = df[df.keep][["month", "series", "index", "inflation", "inflation_source"]].sort_values("month")
    # data checks
    full = pd.date_range(out.month.min(), out.month.max(), freq="MS")
    missing = sorted(set(full) - set(out.month))
    if missing:
        log.warning("CPI months missing: %s", [m.strftime("%Y-%m") for m in missing][:10])
    if not out.inflation.between(-5, 15).all():
        log.error("CPI inflation outside -5..15%%")
    return out


def cpi_targets(cpi):
    cpi = cpi.copy()
    cpi[["fy", "q"]] = cpi.month.apply(lambda t: pd.Series(fy_quarter(t)))
    cpi["h"] = cpi.q.map({"Q1": "H1", "Q2": "H1", "Q3": "H2", "Q4": "H2"})
    rows = []
    for (fy, q), d in cpi.groupby(["fy", "q"]):
        if len(d) == 3:
            rows.append(("CPI", f"{q}:{fy}", round(d.inflation.mean(), 2), "/".join(sorted(d.series.unique()))))
    for (fy, h), d in cpi.groupby(["fy", "h"]):
        if len(d) == 6:
            rows.append(("CPI", f"{h}:{fy}", round(d.inflation.mean(), 2), "/".join(sorted(d.series.unique()))))
    for fy, d in cpi.groupby("fy"):
        if len(d) == 12:
            rows.append(("CPI", f"FY:{fy}", round(d.inflation.mean(), 2), "/".join(sorted(d.series.unique()))))
    return rows


def gdp_levels(name, base):
    d = load(name)
    if d.empty:
        return d
    d["constant_price"] = pd.to_numeric(d.constant_price, errors="coerce")
    d["base"] = base
    return d


def latest_revision(d):
    d = d.copy()
    d["rank"] = d.revision.map({r: i for i, r in enumerate(REVISION_ORDER)}).fillna(99) \
        if "revision" in d and d.revision.notna().any() else 0
    return d.sort_values("rank").groupby([c for c in ("year", "quarter") if c in d], dropna=False).tail(1)


def gdp_growth():
    rows = []
    for base, start_use, end_use in (("2011-12", "2012-13", "2099-00"), ("2022-23", "2023-24", "2099-00")):
        tag = base.replace("-", "_")
        ann = gdp_levels(f"gdp_{base}_annual", base)
        qtr = gdp_levels(f"gdp_{base}_quarterly", base)
        if not ann.empty:
            a = latest_revision(ann).set_index("year").constant_price.sort_index()
            for y in a.index:
                prev = f"{int(y[:4]) - 1}-{y[2:4]}"
                if prev in a.index and start_use <= y <= end_use:
                    rows.append(("GDP", f"FY:{y}", round((a[y] / a[prev] - 1) * 100, 2), base))
        if not qtr.empty:
            q = latest_revision(qtr)
            q = q.set_index(["year", "quarter"]).constant_price
            for (y, qq) in q.index:
                prev = f"{int(y[:4]) - 1}-{y[2:4]}"
                if (prev, qq) in q.index and start_use <= y <= end_use:
                    rows.append(("GDP", f"{qq}:{y}", round((q[(y, qq)] / q[(prev, qq)] - 1) * 100, 2), base))
            # half-years from quarters
            for y in sorted({k[0] for k in q.index}):
                prev = f"{int(y[:4]) - 1}-{y[2:4]}"
                for h, qs in (("H1", ("Q1", "Q2")), ("H2", ("Q3", "Q4"))):
                    if all((y, x) in q.index and (prev, x) in q.index for x in qs) and start_use <= y <= end_use:
                        g = sum(q[(y, x)] for x in qs) / sum(q[(prev, x)] for x in qs) - 1
                        rows.append(("GDP", f"{h}:{y}", round(g * 100, 2), base))
    return rows


def gdp_revisions():
    d = gdp_levels("gdp_2011-12_annual", "2011-12")
    if d.empty or "revision" not in d:
        return pd.DataFrame()
    d["rank"] = d.revision.map({r: i for i, r in enumerate(REVISION_ORDER)}).fillna(99)
    out = []
    for y, g in d.groupby("year"):
        g = g.sort_values("rank")
        if len(g) >= 2:
            out.append({"year": y, "first_release": g.revision.iloc[0], "latest_release": g.revision.iloc[-1],
                        "level_revision_pct": round((g.constant_price.iloc[-1] / g.constant_price.iloc[0] - 1) * 100, 2),
                        "n_releases": len(g)})
    return pd.DataFrame(out)


def main():
    cpi = cpi_monthly()
    cpi.to_csv(PROCESSED / "cpi_monthly.csv", index=False)
    rows = cpi_targets(cpi) + gdp_growth()
    act = pd.DataFrame(rows, columns=["variable", "period", "actual_value", "base"]) \
        .drop_duplicates(["variable", "period", "base"], keep="last")
    act.to_csv(PROCESSED / "actuals.csv", index=False)
    rev = gdp_revisions()
    rev.to_csv(PROCESSED / "gdp_revisions.csv", index=False)
    log.info("CPI months %s to %s; actual targets: %s; GDP revision rows %d",
             cpi.month.min().date(), cpi.month.max().date(), act.variable.value_counts().to_dict(), len(rev))


if __name__ == "__main__":
    main()
