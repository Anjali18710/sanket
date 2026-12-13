r"""
Step 1 - Discover where each dataset lives.

Plain words: RBI's monetary-policy page shows one financial year at a time.
This script "clicks" each year (2016-17 to 2026-27) and saves the page, so we
get the links to every MPC resolution and minutes. It also saves the pages for
lending/deposit rates, the forecasters' survey and the Monetary Policy Report.

Run:  .venv\Scripts\python pipeline\01_discover.py
"""
from common import RAW, session, fetch, aspnet_fields, get_logger

log = get_logger("01_discover")
OUT = RAW / "discover"
BASE = "https://www.rbi.org.in/Scripts/"


def annual_policy_years(s):
    url = BASE + "Annualpolicy.aspx"
    first = s.get(url, timeout=60)
    fields = aspnet_fields(first.text)
    # GetYear("2017") is the 2016-2017 year, ... GetYear("2027") is 2026-2027
    for year in range(2017, 2028):
        data = dict(fields)
        data["hdnYear"] = str(year)
        data["UsrFontCntr$btn"] = ""
        st = fetch(s, url, OUT / f"annualpolicy_{year}.html", method="POST", data=data)
        log.info("annual policy %s -> %s", year, st)


def other_pages(s):
    pages = {
        "walr_outstanding_848": "https://www.rbi.org.in/rbi-sourcefiles/lendingrate/LendingRatesDisplay.aspx?Id=848",
        "walr_fresh_849": "https://www.rbi.org.in/rbi-sourcefiles/lendingrate/LendingRatesDisplay.aspx?Id=849",
        "mclr_bankgroup_844": "https://www.rbi.org.in/rbi-sourcefiles/lendingrate/LendingRatesDisplay.aspx?Id=844",
        "spf_bimonthly_list": BASE + "BimonthlyPublications.aspx?head=Survey%20of%20Professional%20Forecasters%20-%20Bi-monthly",
        "mpr_list": BASE + "HalfYearlyPublications.aspx?head=Monetary%20Policy%20Report",
        "lending_deposit_xlsx_mar2026.xlsx": "https://rbidocs.rbi.org.in/rdocs/content/docs/MLDRSCM30032026.xlsx",
    }
    for name, url in pages.items():
        dest = OUT / (name if "." in name else name + ".html")
        log.info("%s -> %s", name, fetch(s, url, dest))


if __name__ == "__main__":
    s = session()
    annual_policy_years(s)
    other_pages(s)
    log.info("Done. Files are in %s", OUT)
