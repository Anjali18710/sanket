r"""
Step 10 - Tidy RBI's bank lending & deposit rates workbook.

Plain words: RBI's Excel file has one sheet per table. We turn it into one long,
tidy table:  month | bank_group | rate_type | rate
  rate_type: lending_outstanding, lending_fresh, deposit_outstanding, deposit_fresh, mclr_1y_median
  bank_group: public, private, foreign, all_scb
Also: benchmark shares (EBLR / MCLR / base rate) by bank group, and sector-wise
lending rates (e.g. housing) used by the EMI calculator.

Checks: no gaps in months, rates between 0 and 20 per cent.
Outputs: data/processed/bank_rates.csv, benchmark_shares.csv, sector_rates.csv
"""
import sys

import pandas as pd

from common import RAW, PROCESSED, get_logger

log = get_logger("10_bank_rates")
GROUPS = {"public sector banks": "public", "private sector banks": "private",
          "foreign banks": "foreign", "scheduled commercial banks": "all_scb", "all scbs": "all_scb"}
SHEETS = {"Monthly Outstanding Loans WALR": "lending_outstanding",
          "Monthly Fresh Rupee Loans WALR": "lending_fresh",
          "Outstanding Rupee Term Deposits": "deposit_outstanding",
          "Fresh Rupee Term Deposits": "deposit_fresh"}


def workbook_path():
    latest = RAW / "bank_rates" / "latest.txt"
    if latest.exists():
        return RAW / "bank_rates" / latest.read_text(encoding="utf-8").strip()
    fallback = RAW / "discover" / "lending_deposit_xlsx_mar2026.xlsx"
    log.warning("Using older workbook %s (run step 09 for the newest)", fallback.name)
    return fallback


def to_month(v):
    d = pd.to_datetime(v, errors="coerce")
    if pd.isna(d):
        d = pd.to_datetime(str(v), format="%b-%Y", errors="coerce")
    return None if pd.isna(d) else d.to_period("M").to_timestamp()


def locate(raw, labels):
    """Find the header cell (e.g. 'Month-End'); return (row, col)."""
    for i in range(min(15, len(raw))):
        for j in range(raw.shape[1]):
            if str(raw.iat[i, j]).strip().lower() in labels:
                return i, j
    raise ValueError(f"header {labels} not found")


def simple_table(raw, rate_type):
    hdr, j0 = locate(raw, {"month", "month-end", "end month"})
    raw = raw.iloc[:, j0:]
    cols = [str(c).strip().lower() for c in raw.iloc[hdr]]
    out = []
    for _, r in raw.iloc[hdr + 1:].iterrows():
        m = to_month(r.iloc[0])
        if m is None:
            continue
        for j, c in enumerate(cols[1:], 1):
            g = GROUPS.get(c)
            if g and pd.notna(r.iloc[j]):
                out.append((m, g, rate_type, round(float(r.iloc[j]), 4)))
    return out


def mclr_median(raw):
    hdr, j0 = locate(raw, {"month"})
    raw = raw.iloc[:, j0:]
    groups = [GROUPS.get(str(c).strip().lower()) for c in raw.iloc[hdr]]
    # each group spans Min, Max, Median columns; group name sits above "Min"
    out = []
    names = []
    cur = None
    for j in range(raw.shape[1]):
        cur = groups[j] or cur
        names.append(cur)
    sub = [str(x).strip().lower() for x in raw.iloc[hdr + 1]]
    for _, r in raw.iloc[hdr + 2:].iterrows():
        m = to_month(r.iloc[0])
        if m is None:
            continue
        for j in range(1, raw.shape[1]):
            if sub[j] == "median" and pd.notna(r.iloc[j]) and names[j - 2 if j >= 2 else j]:
                g = names[j - 2] if groups[j] is None else groups[j]
                out.append((m, g, "mclr_1y_median", round(float(r.iloc[j]), 4)))
    return out


def benchmark_shares(raw):
    grp_row = raw.index[raw.apply(lambda r: r.astype(str).str.contains("Public Sector Banks").any(), axis=1)][0]
    groups, cur = [], None
    for c in raw.iloc[grp_row]:
        cur = GROUPS.get(str(c).strip().lower(), cur)
        groups.append(cur)
    hdr, j0 = locate(raw, {"end month", "month-end", "month"})
    raw = raw.iloc[:, j0:]
    groups = groups[j0:]
    kinds = [str(c).strip() for c in raw.iloc[hdr]]
    out = []
    for _, r in raw.iloc[hdr + 1:].iterrows():
        m = to_month(r.iloc[0])
        if m is None:
            continue
        for j in range(1, raw.shape[1]):
            if kinds[j] in ("Base Rate", "MCLR", "EBLR", "Others") and pd.notna(r.iloc[j]):
                out.append((m, groups[j], kinds[j], round(float(r.iloc[j]), 2)))
    return pd.DataFrame(out, columns=["month", "bank_group", "benchmark", "share_pct"])


def sector_rates(raw, rate_type):
    hdr, j0 = locate(raw, {"month", "end month"})
    raw = raw.iloc[:, j0:]
    cols = [str(c).strip() for c in raw.iloc[hdr]]
    out = []
    for _, r in raw.iloc[hdr + 1:].iterrows():
        m = to_month(r.iloc[0])
        if m is None:
            continue
        for j, c in enumerate(cols[1:], 1):
            if c and c != "nan" and pd.notna(r.iloc[j]):
                out.append((m, c, rate_type, float(r.iloc[j])))
    return pd.DataFrame(out, columns=["month", "sector", "rate_type", "rate"])


def main():
    path = workbook_path()
    xl = pd.ExcelFile(path)
    log.info("Reading %s (sheets: %s)", path.name, ", ".join(xl.sheet_names))
    rows = []
    for sheet, rt in SHEETS.items():
        rows += simple_table(xl.parse(sheet, header=None), rt)
    rows += mclr_median(xl.parse("Bank Groupwise MCLR", header=None))
    br = pd.DataFrame(rows, columns=["month", "bank_group", "rate_type", "rate"])
    br = br.drop_duplicates(["month", "bank_group", "rate_type"], keep="last").sort_values(["rate_type", "bank_group", "month"])

    problems = []
    if not br.rate.between(0, 20).all():
        problems.append(f"{(~br.rate.between(0, 20)).sum()} rates outside 0-20%")
    for (rt, g), d in br[br.month >= "2017-04-01"].groupby(["rate_type", "bank_group"]):
        full = pd.period_range(d.month.min(), d.month.max(), freq="M").to_timestamp()
        missing = sorted(set(full) - set(d.month))
        if missing:
            log.warning("%s/%s missing %d months, e.g. %s", rt, g, len(missing), missing[:3])
    br.to_csv(PROCESSED / "bank_rates.csv", index=False)
    benchmark_shares(xl.parse("Bank Groupwise Benchmark Share", header=None)).to_csv(
        PROCESSED / "benchmark_shares.csv", index=False)
    sec = pd.concat([sector_rates(xl.parse("Sector-wise Outstanding WALR", header=None), "lending_outstanding"),
                     sector_rates(xl.parse("Sector-wise Fresh WALR", header=None), "lending_fresh")])
    sec.to_csv(PROCESSED / "sector_rates.csv", index=False)
    log.info("bank_rates: %d rows, %s to %s; types %s", len(br), br.month.min().date(), br.month.max().date(),
             br.rate_type.value_counts().to_dict())
    if problems:
        for p in problems:
            log.error("CHECK FAILED - %s", p)
        sys.exit(1)


if __name__ == "__main__":
    main()
