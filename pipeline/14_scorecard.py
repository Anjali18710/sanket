r"""
Step 14 - Forecast scorecard: how accurate were RBI's (and professionals') forecasts?

Plain words, for every forecast:
  error = actual - forecast   (positive = the forecast was too LOW)
  horizon = how many quarters ahead the target period ended, counted from the
            quarter in which the forecast was made (0 = the current quarter)
Summaries:
  mean error (bias)     -> on average too high (<0) or too low (>0)?
  mean absolute error   -> typical size of a miss, ignoring direction
  RMSE                  -> like MAE but punishes big misses more
by variable, horizon, period (pre-COVID / COVID / post-COVID), and RBI vs SPF on
exactly the same targets made on the same dates (a fair head-to-head).

GDP actuals use the base year the forecaster was targeting: forecasts made before
27 Feb 2026 are scored against the 2011-12 base series where available.

Outputs: data/processed/forecast_errors.csv, scorecard_summary.csv,
         scorecard_head_to_head.csv, biggest_misses.csv
"""
import numpy as np
import pandas as pd

from common import PROCESSED, get_logger

log = get_logger("14_scorecard")
REBASE_DATE = "2026-02-27"


def period_end(period):
    kind, fy = period.split(":")
    start = int(fy[:4])
    return pd.Timestamp({"Q1": f"{start}-06-30", "Q2": f"{start}-09-30", "Q3": f"{start}-12-31",
                         "Q4": f"{start + 1}-03-31", "H1": f"{start}-09-30", "H2": f"{start + 1}-03-31",
                         "FY": f"{start + 1}-03-31"}[kind])


def qindex(ts):
    return ts.year * 4 + (ts.month - 1) // 3


def era(ts):
    if ts <= pd.Timestamp("2020-03-31"):
        return "pre-COVID"
    if ts <= pd.Timestamp("2022-03-31"):
        return "COVID (Apr 2020 - Mar 2022)"
    return "post-COVID"


def attach_actuals(f, act):
    out = []
    for r in f.itertuples():
        a = act[(act.variable == r.variable) & (act.period == r.target_period)]
        if r.variable == "GDP" and len(a):
            pref = "2011-12" if r.made_on < REBASE_DATE else "2022-23"
            a = a[a.base == pref] if (a.base == pref).any() else a
        if len(a):
            out.append((a.actual_value.iloc[0], a.base.iloc[0]))
        else:
            out.append((np.nan, None))
    f["actual_value"] = [x[0] for x in out]
    f["actual_base"] = [x[1] for x in out]
    return f


def summarise(df, by):
    g = df.groupby(by)
    return pd.DataFrame({
        "n": g.error.size(),
        "mean_error": g.error.mean().round(2),
        "mae": g.error.apply(lambda e: e.abs().mean()).round(2),
        "rmse": g.error.apply(lambda e: np.sqrt((e ** 2).mean())).round(2),
        "share_within_0_5pp": g.error.apply(lambda e: (e.abs() <= 0.5).mean()).round(2),
    }).reset_index()


def main():
    rbi = pd.read_csv(PROCESSED / "forecasts_rbi.csv")
    spf = pd.read_csv(PROCESSED / "forecasts_spf.csv")
    act = pd.read_csv(PROCESSED / "actuals.csv")
    f = pd.concat([rbi.assign(source="RBI"), spf.assign(source="SPF")], ignore_index=True)
    f = attach_actuals(f, act)
    f["target_end"] = f.target_period.map(period_end)
    f["horizon_q"] = f.target_end.map(qindex) - pd.to_datetime(f.made_on).map(qindex)
    f = f[f.horizon_q >= 0]
    f["horizon"] = f.horizon_q.clip(upper=4).map({0: "0 (current quarter)", 1: "1 quarter ahead",
                                                  2: "2 quarters ahead", 3: "3 quarters ahead",
                                                  4: "4+ quarters ahead"})
    f["period_kind"] = f.target_period.str[:2].map({"Q1": "quarter", "Q2": "quarter", "Q3": "quarter",
                                                   "Q4": "quarter", "H1": "half-year", "H2": "half-year",
                                                   "FY": "full year"})
    f["era"] = f.target_end.map(era)
    f["error"] = (f.actual_value - f.forecast_value).round(2)
    scored = f.dropna(subset=["error"]).copy()
    cols = ["source", "meeting_no", "made_on", "variable", "target_period", "period_kind", "horizon_q",
            "horizon", "era", "forecast_value", "forecast_low", "forecast_high", "actual_value",
            "actual_base", "error", "source_sentence"]
    scored[[c for c in cols if c in scored]].to_csv(PROCESSED / "forecast_errors.csv", index=False)

    summ = pd.concat([
        summarise(scored, ["source", "variable"]).assign(cut="overall"),
        summarise(scored, ["source", "variable", "horizon"]).assign(cut="by horizon"),
        summarise(scored, ["source", "variable", "era"]).assign(cut="by period"),
        summarise(scored, ["source", "variable", "period_kind"]).assign(cut="by target type"),
    ], ignore_index=True)
    summ.to_csv(PROCESSED / "scorecard_summary.csv", index=False)

    # head-to-head: same made_on date, same variable, same target
    r = scored[scored.source == "RBI"][["made_on", "variable", "target_period", "horizon", "era",
                                        "forecast_value", "actual_value", "error"]]
    s = scored[scored.source == "SPF"][["made_on", "variable", "target_period", "forecast_value", "error"]]
    h = r.merge(s, on=["made_on", "variable", "target_period"], suffixes=("_rbi", "_spf"))
    h["rbi_closer"] = h.error_rbi.abs() < h.error_spf.abs()
    h.to_csv(PROCESSED / "scorecard_head_to_head.csv", index=False)
    rng = np.random.default_rng(42)
    for v, d in h.groupby("variable"):
        diff = (d.error_rbi.abs() - d.error_spf.abs()).values
        boots = [rng.choice(diff, len(diff)).mean() for _ in range(2000)]
        log.info("%s head-to-head: %d pairs, RBI MAE %.2f vs SPF MAE %.2f; RBI closer %.0f%% of the time; "
                 "MAE difference 95%% CI [%.2f, %.2f]", v, len(d), d.error_rbi.abs().mean(),
                 d.error_spf.abs().mean(), d.rbi_closer.mean() * 100, *np.percentile(boots, [2.5, 97.5]))

    misses = scored[scored.source == "RBI"].assign(abs_error=lambda d: d.error.abs()) \
        .sort_values("abs_error", ascending=False).head(15)
    misses[["made_on", "variable", "target_period", "horizon", "forecast_value", "actual_value", "error",
            "source_sentence"]].to_csv(PROCESSED / "biggest_misses.csv", index=False)
    o = summ[summ.cut == "overall"]
    log.info("Scored forecasts: %d (RBI %d, SPF %d)\n%s", len(scored), (scored.source == "RBI").sum(),
             (scored.source == "SPF").sum(), o.to_string(index=False))


if __name__ == "__main__":
    main()
