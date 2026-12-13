r"""
Step 0 - Probe data sources.

Plain words: before writing the real download scripts, we visit each website
once and save what comes back, so we can see which pages load, what format
they are in, and where the download links are. Nothing is analysed here.

Run from the project folder:
    .venv\Scripts\python pipeline\00_probe.py
Output:
    data/raw/probe/<name>.html (or .xlsx/.pdf)  - the saved pages
    data/raw/probe/_summary.json                - status of every page
"""
import json
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "probe"
OUT.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

# name -> url. Several are guesses; the point of this script is to find out.
CANDIDATES = {
    # MPC statements / resolutions / minutes
    "rbi_annualpolicy": "https://www.rbi.org.in/Scripts/Annualpolicy.aspx",
    "rbi_pr_listing": "https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx",
    "rbi_resolution_dec2026": "https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=64116",
    "rbi_new_monetary_policy": "https://website.rbi.org.in/web/rbi/monetary-policy",
    "rbi_new_mpc": "https://website.rbi.org.in/web/rbi/monetary-policy/monetary-policy-committee",
    "rbi_new_press_releases": "https://website.rbi.org.in/web/rbi/press-releases",
    # Bank lending / deposit rates
    "rbi_lending_rates": "https://www.rbi.org.in/rbi-sourcefiles/lendingrate/LendingRates.aspx",
    "rbi_monthly_table_dec2025": "https://rbi.org.in/documents/d/rbi/monthly-website-table-december-2025",
    "rbi_lending_pr_mar2026": "https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=62471",
    # DBIE (RBI database)
    "rbi_dbie": "https://data.rbi.org.in/DBIE/",
    # Surveys (SPF) and publications
    "rbi_publications": "https://www.rbi.org.in/Scripts/Publications.aspx",
    # Bond yields
    "fbil_home": "https://www.fbil.org.in/",
    # Inflation / GDP
    "mospi_home": "https://www.mospi.gov.in/",
    "mospi_cpi": "https://cpi.mospi.gov.in/",
    "mospi_esankhyiki": "https://esankhyiki.mospi.gov.in/",
}

KEYWORDS = ["monetary", "mpc", "minutes", "resolution", "lending", "deposit",
            "walr", "spf", "forecast", "survey", "yield", "g-sec", "gsec",
            "cpi", "gdp", ".xls", ".xlsx", ".pdf", ".csv"]


def probe(name, url):
    rec = {"name": name, "url": url}
    try:
        r = requests.get(url, headers=HEADERS, timeout=40, allow_redirects=True)
        ctype = r.headers.get("Content-Type", "")
        rec.update(status=r.status_code, final_url=r.url, content_type=ctype,
                   bytes=len(r.content))
        ext = ".html"
        if "spreadsheet" in ctype or "excel" in ctype:
            ext = ".xlsx"
        elif "pdf" in ctype:
            ext = ".pdf"
        (OUT / f"{name}{ext}").write_bytes(r.content)
        if ext == ".html":
            soup = BeautifulSoup(r.text, "lxml")
            rec["title"] = (soup.title.string or "").strip() if soup.title else ""
            links = []
            for a in soup.find_all("a", href=True):
                text = " ".join(a.get_text(" ").split())[:120]
                href = a["href"]
                blob = (text + " " + href).lower()
                if any(k in blob for k in KEYWORDS):
                    links.append({"text": text, "href": href})
            rec["n_links_total"] = len(soup.find_all("a", href=True))
            rec["relevant_links_sample"] = links[:60]
            rec["has_aspnet_viewstate"] = bool(soup.find("input", {"name": "__VIEWSTATE"}))
            rec["selects"] = [
                {"name": s.get("name"), "id": s.get("id"),
                 "options": [o.get_text(strip=True) for o in s.find_all("option")][:20]}
                for s in soup.find_all("select")
            ]
    except Exception as e:  # record the failure instead of crashing
        rec.update(status="ERROR", error=f"{type(e).__name__}: {e}")
    return rec


def main():
    results = []
    for name, url in CANDIDATES.items():
        rec = probe(name, url)
        results.append(rec)
        print(f"{name:28s} {rec.get('status')!s:6s} {rec.get('bytes', 0):>9} bytes  {rec.get('title', rec.get('error', ''))[:60]}")
        time.sleep(1.5)  # be polite to the servers
    (OUT / "_summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved {len(results)} results to {OUT / '_summary.json'}")


if __name__ == "__main__":
    main()
