r"""Shared helpers: paths, a polite HTTP session, and a simple logger."""
import logging
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
MANUAL = ROOT / "data" / "manual"
LOGS = ROOT / "logs"
for p in (RAW, INTERIM, PROCESSED, MANUAL, LOGS):
    p.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}


def get_logger(name):
    log = logging.getLogger(name)
    if not log.handlers:
        log.setLevel(logging.INFO)
        fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
        fh = logging.FileHandler(LOGS / f"{name}.log", encoding="utf-8")
        fh.setFormatter(fmt)
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        log.addHandler(fh)
        log.addHandler(sh)
    return log


def session():
    s = requests.Session()
    s.headers.update(HEADERS)
    return s


def fetch(s, url, dest: Path, pause=1.2, method="GET", data=None, skip_existing=True):
    """Download url to dest (skips if already downloaded). Returns status or 'cached'."""
    if skip_existing and dest.exists() and dest.stat().st_size > 0:
        return "cached"
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        try:
            r = s.request(method, url, data=data, timeout=60)
            if r.status_code == 200:
                dest.write_bytes(r.content)
            time.sleep(pause)
            return r.status_code
        except requests.RequestException:
            time.sleep(3 * (attempt + 1))
    return "ERROR"


def aspnet_fields(html):
    soup = BeautifulSoup(html, "lxml")
    out = {}
    for name in ("__VIEWSTATE", "__VIEWSTATEGENERATOR", "__EVENTVALIDATION",
                 "__EVENTTARGET", "__EVENTARGUMENT"):
        tag = soup.find("input", {"name": name})
        out[name] = tag.get("value", "") if tag else ""
    return out
