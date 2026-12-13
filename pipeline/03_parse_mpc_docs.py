r"""
Step 3 - Turn the saved MPC web pages into clean text.

Plain words: each saved page has menus, headers and footers around the real
content. This keeps only the title, the release date and the body text, and
labels each document as a resolution, minutes, Governor's statement, etc.
No internet needed.

Run:  .venv\Scripts\python pipeline\03_parse_mpc_docs.py
Output: data/interim/mpc_docs.csv
"""
import csv
import re
from datetime import datetime

import pandas as pd
from bs4 import BeautifulSoup

from common import RAW, INTERIM, get_logger

log = get_logger("03_parse_mpc_docs")


def classify(title):
    t = title.lower()
    if "minutes" in t:
        return "minutes"
    if "developmental and regulatory" in t:
        return "dev_reg"
    if "governor" in t and ("statement" in t or "remarks" in t):
        return "governor_statement"
    if "resolution" in t or "monetary policy statement" in t or "monetary policy decision" in t:
        return "resolution"
    return "other"


def parse_page(path):
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "lxml")
    headers = [" ".join(td.get_text(" ").split()) for td in soup.find_all(class_="tableheader")]
    date_txt = next((h for h in headers if h.startswith("Date :")), "")
    title = next((h for h in headers if h and not h.startswith("(") and not h.startswith("Date :")), "")
    try:
        date = datetime.strptime(date_txt.replace("Date :", "").strip(), "%b %d, %Y").date()
    except ValueError:
        date = None
    # Body: the table cell holding the title; take text after the title up to the footer
    full = soup.get_text("\n")
    start = full.find(title) + len(title) if title else 0
    end_m = re.search(r"Press Release\s*:\s*\d{4}-\d{4}/\d+", full[start:])
    body = full[start: start + end_m.start()] if end_m else full[start:]
    lines = [" ".join(l.split()) for l in body.split("\n")]
    body = "\n".join(l for l in lines if l)
    return date, title, body


def main():
    idx = pd.read_csv(RAW / "mpc" / "_index.csv", dtype=str)
    rows = []
    for r in idx.itertuples():
        p = RAW / "mpc" / f"prid_{r.prid}.html"
        if not p.exists():
            log.warning("missing file for prid %s", r.prid)
            continue
        date, title, body = parse_page(p)
        rows.append({"prid": int(r.prid), "release_date": date, "title": title,
                     "doc_type": classify(title), "n_chars": len(body), "text": body})
    df = pd.DataFrame(rows).sort_values("release_date")
    df.to_csv(INTERIM / "mpc_docs.csv", index=False, quoting=csv.QUOTE_NONNUMERIC)
    log.info("Parsed %d documents: %s", len(df), df.doc_type.value_counts().to_dict())


if __name__ == "__main__":
    main()
