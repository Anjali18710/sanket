r"""
Step 9 - Download actual CPI inflation and GDP from MOSPI's public data API.

Plain words: to score RBI's forecasts we need what actually happened.
This calls the same public API that MOSPI's eSankhyiki website uses
(api.mospi.gov.in, no login needed) and saves the raw answers as JSON:
  - CPI (Combined, All-India, General index), old base 2012=100 (Jan 2013 - Dec 2025)
  - CPI new base 2024=100 (current series from Jan 2025, plus its back series)
  - GDP at constant prices, annual + quarterly, old base 2011-12 and new base 2022-23.
    Annual data include each release (advance / provisional / revised estimates).

Run:  .venv\Scripts\python pipeline\09_download_actuals.py
"""
import json
import time

from common import RAW, session, get_logger

log = get_logger("09_download_actuals")
API = "https://api.mospi.gov.in/api/"
OUT = RAW / "actuals"
OUT.mkdir(parents=True, exist_ok=True)


def get_all(s, path, params):
    rows, page = [], 1
    while True:
        r = s.get(API + path, params={**params, "page": page, "limit": 100}, timeout=60)
        r.raise_for_status()
        js = r.json()
        rows += js.get("data") or []
        meta = js.get("meta_data") or {}
        if page >= int(meta.get("totalPages", 1) or 1):
            return rows
        page += 1
        time.sleep(0.5)


JOBS = {
    "cpi_2012": ("cpi/getCPIData", dict(base_year=2012, level="Group", isView="table", series="Current",
                                         state_code=99, sector_code=3, group_code=0)),
    "cpi_2024_current": ("cpi/getCPIData", dict(base_year=2024, level="Group", isView="table", series="Current",
                                                 state_code=1, sector_code=3, division_code=0)),
    "cpi_2024_back": ("cpi/getCPIData", dict(base_year=2024, level="Group", isView="table", series="Back",
                                              state_code=1, sector_code=3, division_code=0)),
}
for by in ("2011-12", "2022-23"):
    for fq, name in ((1, "annual"), (2, "quarterly")):
        JOBS[f"gdp_{by}_{name}"] = ("nas/getNASData", dict(base_year=by, series="Current", frequency_code=fq,
                                                           indicator_code=5, account_code=1))

# Newest "Lending and Deposit Rates of SCBs" press release (update after each monthly release).
LENDING_PRESS_RELEASE_PRID = 64080   # Nov 30, 2026 release (data up to Oct 2026)


def lending_workbook(s):
    import re
    url = f"https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid={LENDING_PRESS_RELEASE_PRID}"
    html = s.get(url, timeout=60).text
    m = re.search(r'href="([^"]+\.xlsx)"', html, re.I)
    if not m:
        log.error("No Excel link found on press release %s", LENDING_PRESS_RELEASE_PRID)
        return
    link = m.group(1)
    name = link.rsplit("/", 1)[-1]
    dest = RAW / "bank_rates" / name
    dest.parent.mkdir(exist_ok=True)
    r = s.get(link, timeout=60)
    if r.ok and r.content[:2] == b"PK":
        dest.write_bytes(r.content)
        (RAW / "bank_rates" / "latest.txt").write_text(name, encoding="utf-8")
        log.info("Lending/deposit workbook saved: %s", name)
    else:
        log.error("Download failed for %s (%s)", link, r.status_code)


if __name__ == "__main__":
    s = session()
    lending_workbook(s)
    s.headers.update({"Origin": "https://esankhyiki.mospi.gov.in",
                      "Referer": "https://esankhyiki.mospi.gov.in/"})
    for name, (path, params) in JOBS.items():
        try:
            rows = get_all(s, path, params)
            (OUT / f"{name}.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
            log.info("%-24s %5d rows", name, len(rows))
        except Exception as e:
            log.error("%s failed: %s", name, e)
