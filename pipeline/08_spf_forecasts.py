r"""
Step 8 - Extract professional forecasters' (SPF) median forecasts.

Plain words: RBI surveys ~25-40 banks, brokers and research firms before each
MPC meeting and publishes their MEDIAN forecasts. We read the tables for
real GDP growth (yearly and quarterly) and CPI inflation (quarterly) so we can
compare RBI's forecasts with the professionals'.

Output: data/processed/forecasts_spf.csv
"""
import re
from datetime import datetime

import pandas as pd
from bs4 import BeautifulSoup

from common import RAW, PROCESSED, get_logger

log = get_logger("08_spf_forecasts")
FY = re.compile(r"^(20\d\d-\d\d)$")
QP = re.compile(r"^(Q[1-4]):\s?((?:20)?\d\d-\d\d)$")


def num(cell):
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?)", cell.replace("(-)", "-"))
    return float(m.group(1)) if m else None


def var_of(label):
    l = label.lower()
    if l.startswith("real gdp") or l.startswith("gdp at constant") or l == "gdp":
        return "GDP"
    if l.startswith("real gva") or l.startswith("gva at basic"):
        return "GVA"
    if ("cpi" in l and ("combined" in l or "headline" in l or "general" in l)) and "core" not in l \
            and "excluding" not in l:
        return "CPI"
    return None


def parse_page(path):
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "lxml")
    headers = [" ".join(td.get_text(" ").split()) for td in soup.find_all(class_="tableheader")]
    d = next((h for h in headers if h.startswith("Date :")), "")
    try:
        date = datetime.strptime(d.replace("Date :", "").strip(), "%b %d, %Y").date().isoformat()
    except ValueError:
        date = None
    out = []
    for t in soup.find_all("table"):
        rows = [[" ".join(c.get_text(" ").split()) for c in tr.find_all(["td", "th"])] for tr in t.find_all("tr")]
        if not rows or len(rows) > 40:
            continue
        title = " ".join(rows[0])[:200].lower()
        if "median" not in title or "annex" in title:
            continue
        periods = None
        for r in rows:
            cells = [c for c in r if c != ""]
            if not cells:
                continue
            if periods is None and all(FY.match(c) or QP.match(c) for c in cells) and len(cells) >= 1:
                periods = []
                for c in cells:
                    if FY.match(c):
                        periods.append(f"FY:{c}")
                    else:
                        q, y = QP.match(c).groups()
                        y = "20" + y if re.fullmatch(r"\d\d-\d\d", y) else y   # "17-18" -> "2017-18"
                        periods.append(f"{q}:{y}")
                continue
            if periods and var_of(cells[0]):
                vals = [num(c) for c in cells[1:]]
                for p, v in zip(periods, vals):
                    if v is not None:
                        out.append({"made_on": date, "variable": var_of(cells[0]),
                                    "target_period": p, "forecast_value": v})
    return out


def main():
    idx = pd.read_csv(RAW / "spf" / "_index.csv")
    rows = []
    for r in idx.itertuples():
        p = RAW / "spf" / f"spf_{r.id}.html"
        if not p.exists():
            continue
        rnd = re.search(r"(\d+)(?:st|nd|rd|th)?\s*Round|Round\s*(\d+)", r.title)
        for x in parse_page(p):
            x["spf_round"] = int(rnd.group(1) or rnd.group(2)) if rnd else None
            rows.append(x)
    df = pd.DataFrame(rows).drop_duplicates(["made_on", "variable", "target_period"])
    # use GVA only where GDP is missing for that round & period (early rounds)
    gdp = df[df.variable == "GDP"]
    gva = df[df.variable == "GVA"]
    key = set(zip(gdp.made_on, gdp.target_period))
    gva = gva[[k not in key for k in zip(gva.made_on, gva.target_period)]].assign(variable="GDP", note="GVA used")
    df = pd.concat([df[df.variable != "GVA"], gva]).sort_values(["made_on", "variable", "target_period"])
    df["source"] = "SPF"
    df.to_csv(PROCESSED / "forecasts_spf.csv", index=False)
    log.info("SPF forecasts: %d rows from %d rounds (%s to %s); by variable %s", len(df),
             df.made_on.nunique(), df.made_on.min(), df.made_on.max(), df.variable.value_counts().to_dict())


if __name__ == "__main__":
    main()
