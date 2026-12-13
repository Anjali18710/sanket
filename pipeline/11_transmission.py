r"""
Step 11 - Rate transmission ("Your wallet").

Plain words: when RBI moves the repo rate, how much of that move shows up in
banks' loan and deposit rates, and how fast?

Method (simple and auditable):
 1. Build the month-end repo rate from the meetings table.
 2. Split history into RATE CYCLES: a run of moves in the same direction
    (e.g. the May 2022 - Feb 2023 hiking cycle, +250 bps).
 3. For each cycle and each bank rate, measure the change from the month
    before the cycle's first move to 0, 3, 6 and 12 months after its last move
    (stopping early if the next cycle starts or data run out).
    pass-through % = change in bank rate / total change in repo x 100
 4. Lag = months after the first move until the bank rate had covered half of
    its 12-month change.

Outputs: data/processed/policy_rates.csv, rate_cycles.csv, transmission.csv,
         calculator_params.json
"""
import json

import numpy as np
import pandas as pd

from common import PROCESSED, get_logger

log = get_logger("11_transmission")
HORIZONS = [0, 3, 6, 12]


def monthly_repo(meetings):
    m = meetings[meetings.decision.isin(["hike", "cut", "hold"])].copy()
    m["decision_date"] = pd.to_datetime(m.decision_date)
    months = pd.period_range("2016-04", pd.Timestamp.today().to_period("M"), freq="M")
    rows = []
    for p in months:
        end = p.to_timestamp(how="end")
        past = m[m.decision_date <= end]
        rate = past.repo_after.iloc[-1] if len(past) else 6.50
        rows.append((p.to_timestamp(), rate))
    return pd.DataFrame(rows, columns=["month", "repo_rate"])


def cycles(meetings):
    mv = meetings[meetings.change_bps.fillna(0) != 0].copy()
    mv["direction"] = np.sign(mv.change_bps)
    out, cur = [], None
    for r in mv.itertuples():
        if cur and cur["direction"] == r.direction:
            cur["last_move"] = r.decision_date
            cur["total_bps"] += r.change_bps
            cur["n_moves"] += 1
        else:
            if cur:
                out.append(cur)
            cur = {"direction": r.direction, "first_move": r.decision_date, "last_move": r.decision_date,
                   "total_bps": r.change_bps, "n_moves": 1}
    out.append(cur)
    c = pd.DataFrame(out)
    c["cycle"] = [f"{'Easing' if d < 0 else 'Tightening'} {f[:7]} to {l[:7]}"
                  for d, f, l in zip(c.direction, c.first_move, c.last_move)]
    c["type"] = np.where(c.direction < 0, "easing", "tightening")
    c["next_first_move"] = list(c.first_move.iloc[1:]) + [None]
    return c


def main():
    meetings = pd.read_csv(PROCESSED / "meetings.csv")
    br = pd.read_csv(PROCESSED / "bank_rates.csv", parse_dates=["month"])
    sec = pd.read_csv(PROCESSED / "sector_rates.csv", parse_dates=["month"])
    housing = sec[sec.sector == "Housing"].assign(bank_group="all_scb",
                                                  rate_type=lambda d: "housing_" + d.rate_type)
    br = pd.concat([br, housing[["month", "bank_group", "rate_type", "rate"]]])
    repo = monthly_repo(meetings)
    repo.to_csv(PROCESSED / "policy_rates.csv", index=False)
    cyc = cycles(meetings)
    cyc.to_csv(PROCESSED / "rate_cycles.csv", index=False)
    data_end = br.month.max()

    rows = []
    for c in cyc.itertuples():
        base = pd.Timestamp(c.first_move).to_period("M").to_timestamp() - pd.DateOffset(months=1)
        last = pd.Timestamp(c.last_move).to_period("M").to_timestamp()
        stop = (pd.Timestamp(c.next_first_move).to_period("M").to_timestamp() - pd.DateOffset(months=1)
                if c.next_first_move else data_end)
        for (rt, g), s in br.groupby(["rate_type", "bank_group"]):
            s = s.set_index("month").rate
            if base not in s.index:
                continue
            rec = {"cycle": c.cycle, "type": c.type, "repo_change_bps": c.total_bps,
                   "rate_type": rt, "bank_group": g, "base_month": base.date(), "base_rate": s[base],
                   "eblr_era": pd.Timestamp(c.first_move) >= pd.Timestamp("2019-10-01")}
            for h in HORIZONS:
                t = last + pd.DateOffset(months=h)
                ok = t <= min(stop, data_end) and t in s.index
                chg = round((s[t] - s[base]) * 100, 1) if ok else None
                rec[f"chg_bps_{h}m"] = chg
                rec[f"passthrough_pct_{h}m"] = round(chg / c.total_bps * 100, 1) if chg is not None else None
            # lag to half of the 12m (or last available) change
            final = next((rec[f"chg_bps_{h}m"] for h in (12, 6, 3, 0) if rec[f"chg_bps_{h}m"] is not None), None)
            lag = None
            if final and abs(final) >= 5:
                path = s[(s.index > base) & (s.index <= min(stop, data_end))]
                hit = path[(path - s[base]) * 100 * np.sign(final) >= abs(final) / 2]
                if len(hit):
                    first = pd.Timestamp(c.first_move).to_period("M").to_timestamp()
                    lag = (hit.index[0].year - first.year) * 12 + hit.index[0].month - first.month
            rec["months_to_half"] = lag
            rows.append(rec)
    t = pd.DataFrame(rows)
    t.to_csv(PROCESSED / "transmission.csv", index=False)

    # parameters for the calculator: pass-through after 6 months, EBLR-era cycles
    def rng(rt, g="all_scb", h=6):
        x = t[(t.rate_type == rt) & (t.bank_group == g) & t.eblr_era][f"passthrough_pct_{h}m"].dropna()
        return {"low": round(float(x.min()), 1), "typical": round(float(x.median()), 1), "high": round(float(x.max()), 1),
                "n_cycles": int(len(x))} if len(x) else None
    params = {
        "horizon_months": 6,
        "home_loan_outstanding": rng("housing_lending_outstanding"),
        "home_loan_fresh": rng("housing_lending_fresh"),
        "all_loans_outstanding": rng("lending_outstanding"),
        "all_loans_fresh": rng("lending_fresh"),
        "fd_fresh": rng("deposit_fresh"),
        "fd_outstanding": rng("deposit_outstanding"),
        "note": "Share of a repo change that reached the average bank rate within 6 months of the "
                "last move, across cycles since Oct 2019 (EBLR era). Averages across banks, not any single bank.",
        "data_through": str(data_end.date()),
    }
    (PROCESSED / "calculator_params.json").write_text(json.dumps(params, indent=2))
    log.info("Cycles: %s", "; ".join(f"{a} ({b:+.0f} bps)" for a, b in zip(cyc.cycle, cyc.total_bps)))
    log.info("Transmission rows: %d. Data through %s", len(t), data_end.date())


if __name__ == "__main__":
    main()
