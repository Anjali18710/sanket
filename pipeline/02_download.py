r"""
Step 2 - Download the raw data.

Plain words: using the links found in step 1, this saves
  (a) every MPC resolution, minutes and Governor's statement page (2016-17 onwards),
  (b) the newest RBI lending/deposit-rate Excel file (it holds the full history),
  (c) every Survey of Professional Forecasters (SPF) results page.
It can be stopped and re-run safely: files already downloaded are skipped.
Takes about 8-12 minutes because it waits ~1 second between requests.

Run:  .venv\Scripts\python pipeline\02_download.py
"""
import csv
import datetime as dt
import re

from bs4 import BeautifulSoup

from common import RAW, session, fetch, aspnet_fields, get_logger

log = get_logger("02_download")
DISC = RAW / "discover"
BASE = "https://www.rbi.org.in/Scripts/"
KEEP = re.compile(r"minutes|full document|governor.s statement|resolution|"
                  r"meeting of the monetary policy committee|monetary policy statement",
                  re.I)


# ---------- (a) MPC documents ----------
def mpc_documents(s):
    rows, seen = [], set()
    for f in sorted(DISC.glob("annualpolicy_*.html")):
        fy = f.stem.split("_")[1]
        soup = BeautifulSoup(f.read_text(encoding="utf-8", errors="ignore"), "lxml")
        for a in soup.find_all("a", href=True):
            text = " ".join(a.get_text(" ").split())
            m = re.search(r"prid=(\d+)", a["href"])
            if not m or not KEEP.search(text):
                continue
            prid = m.group(1)
            if prid in seen:
                continue
            seen.add(prid)
            rows.append({"fy_end": fy, "prid": prid, "link_text": text})
    out = RAW / "mpc"
    out.mkdir(exist_ok=True)
    with open(out / "_index.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["fy_end", "prid", "link_text", "status"])
        w.writeheader()
        for i, r in enumerate(rows, 1):
            url = f"{BASE}BS_PressReleaseDisplay.aspx?prid={r['prid']}"
            r["status"] = fetch(s, url, out / f"prid_{r['prid']}.html")
            w.writerow(r)
            if i % 20 == 0:
                log.info("MPC docs: %d / %d", i, len(rows))
    log.info("MPC docs done: %d pages", len(rows))


# ---------- (b) newest lending & deposit rates workbook ----------
def lending_workbook(s):
    out = RAW / "bank_rates"
    out.mkdir(exist_ok=True)
    today = dt.date.today()
    for back in range(0, 75):  # RBI names the file by its release date
        d = today - dt.timedelta(days=back)
        name = f"MLDRSCM{d:%d%m%Y}.xlsx"
        url = f"https://rbidocs.rbi.org.in/rdocs/content/docs/{name}"
        r = s.get(url, timeout=60)
        if r.status_code == 200 and r.content[:2] == b"PK":
            (out / name).write_bytes(r.content)
            (out / "latest.txt").write_text(name, encoding="utf-8")
            log.info("Lending/deposit workbook found: %s", name)
            return
    log.warning("No lending workbook found in the last 75 days - will need a manual download")


# ---------- (c) Survey of Professional Forecasters ----------
def spf(s):
    out = RAW / "spf"
    out.mkdir(exist_ok=True)
    list_url = BASE + "BimonthlyPublications.aspx?head=Survey%20of%20Professional%20Forecasters%20-%20Bi-monthly"
    first = s.get(list_url, timeout=60)
    fields = aspnet_fields(first.text)
    ids = {}
    for year in range(2016, dt.date.today().year + 1):
        for month in range(1, 13):
            data = dict(fields, hdnYear=str(year), hdnMonth=str(month))
            data["UsrFontCntr$btn"] = ""
            dest = out / "lists" / f"list_{year}_{month:02d}.html"
            fetch(s, list_url, dest, method="POST", data=data, pause=0.8)
            if not dest.exists():
                continue
            soup = BeautifulSoup(dest.read_text(encoding="utf-8", errors="ignore"), "lxml")
            for a in soup.find_all("a", href=True):
                m = re.search(r"PublicationsView\.aspx\?id=(\d+)", a["href"])
                if m and "Forecasters" in a.get_text():
                    ids[m.group(1)] = " ".join(a.get_text(" ").split())
    log.info("SPF rounds found: %d", len(ids))
    with open(out / "_index.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "title", "status"])
        for pid, title in sorted(ids.items()):
            st = fetch(s, f"{BASE}PublicationsView.aspx?id={pid}", out / f"spf_{pid}.html")
            w.writerow([pid, title, st])
    log.info("SPF done")


if __name__ == "__main__":
    s = session()
    mpc_documents(s)
    lending_workbook(s)
    spf(s)
    log.info("All downloads finished.")
