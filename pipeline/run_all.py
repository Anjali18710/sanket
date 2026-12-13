r"""
Run the whole pipeline - use this after every MPC meeting.

Plain words: downloads anything new, rebuilds every table, re-checks the data,
loads the database, and refreshes the website data and the Excel model.
If any step's checks fail, it stops there and nothing after it runs.

  .venv\Scripts\python pipeline\run_all.py             (full update)
  .venv\Scripts\python pipeline\run_all.py --no-db     (skip the database load)
  .venv\Scripts\python pipeline\run_all.py --offline   (no downloads; rebuild from saved files)

After a new MPC meeting also update LENDING_PRESS_RELEASE_PRID in step 09 when
RBI publishes its next monthly lending-rate release.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOWNLOAD = ["01_discover.py", "02_download.py", "09_download_actuals.py"]
BUILD = ["03_parse_mpc_docs.py", "04_build_meetings.py", "05_sentences.py", "07_rbi_forecasts.py",
         "08_spf_forecasts.py", "10_bank_rates.py", "11_transmission.py", "12_tone.py", "13_actuals.py",
         "14_scorecard.py", "15_tone_tests.py"]
DB = ["16_load_db.py"]
PUBLISH = ["17_export_json.py", "18_excel.py"]


def main():
    args = set(sys.argv[1:])
    steps = ([] if "--offline" in args else DOWNLOAD) + BUILD + ([] if "--no-db" in args else DB) + PUBLISH
    for s in steps:
        print(f"\n=== {s} ===", flush=True)
        r = subprocess.run([sys.executable, str(HERE / s)], cwd=HERE)
        if r.returncode != 0:
            print(f"\nSTOPPED: {s} failed its checks. Nothing after it was run. See logs/ for details.")
            sys.exit(r.returncode)
    print("\nAll steps finished. Website data (web/public/data) and the Excel model are refreshed.")


if __name__ == "__main__":
    main()
