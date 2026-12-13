r"""
Step 17 - Export small JSON files for the website (web/public/data/).

Plain words: the website has no server. It just reads these JSON files, so
everything it shows was computed by the pipeline and can be traced back.
"""
import json
from datetime import date

import numpy as np
import pandas as pd

from common import ROOT, PROCESSED, get_logger

log = get_logger("17_export_json")
OUT = ROOT / "web" / "public" / "data"
OUT.mkdir(parents=True, exist_ok=True)
P = PROCESSED


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if np.isnan(o) else round(float(o), 4)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, date)):
        return str(o)[:10]
    return o


def records(df):
    return clean(df.replace({np.nan: None}).to_dict("records"))


def write(name, obj):
    (OUT / f"{name}.json").write_text(json.dumps(clean(obj), ensure_ascii=False, separators=(",", ":")),
                                     encoding="utf-8")
    log.info("wrote %s.json (%.0f KB)", name, (OUT / f"{name}.json").stat().st_size / 1024)


def emi(principal, annual_rate, years):
    r, n = annual_rate / 1200, years * 12
    return principal * r * (1 + r) ** n / ((1 + r) ** n - 1)


MISS_CONTEXT = {
    ("GDP", "2020-21"): "COVID-19 lockdown from late March 2020; no forecaster anticipated it.",
    ("GDP", "2019-20"): "The 2019-20 slowdown (weak consumption, stress at non-bank lenders) was deeper than expected; COVID hit at the very end of the year.",
    ("GDP", "2021-22"): "Growth rates swung wildly on base effects after the 2020 collapse and the second COVID wave.",
    ("GDP", "2022-23"): "Base effects from 2021-22 and the commodity shock after the Russia-Ukraine war.",
    ("CPI", "2019-20"): "Vegetable prices, especially onions, spiked from late 2019 after unseasonal rains (RBI itself cited the onion shock).",
    ("CPI", "2020-21"): "COVID supply disruptions kept food prices high through 2020.",
    ("CPI", "2022-23"): "Food and commodity prices surged after the Russia-Ukraine war began in February 2022.",
    ("CPI", "2025-26"): "Food prices fell far more than expected in 2025, pushing inflation to record lows.",
}


def main():
    meetings = pd.read_csv(P / "meetings.csv")
    tone = pd.read_csv(P / "tone_scores.csv")
    votes = pd.read_csv(P / "member_votes.csv")
    tests = json.loads((P / "tone_tests.json").read_text())
    lex = json.loads((ROOT / "config" / "tone_lexicon.json").read_text(encoding="utf-8"))
    br = pd.read_csv(P / "bank_rates.csv")
    repo = pd.read_csv(P / "policy_rates.csv")
    tr = pd.read_csv(P / "transmission.csv")
    shares = pd.read_csv(P / "benchmark_shares.csv")
    sec = pd.read_csv(P / "sector_rates.csv")
    params = json.loads((P / "calculator_params.json").read_text())
    fe = pd.read_csv(P / "forecast_errors.csv")
    summ = pd.read_csv(P / "scorecard_summary.csv")
    h2h = pd.read_csv(P / "scorecard_head_to_head.csv")
    rev = pd.read_csv(P / "gdp_revisions.csv")
    members = pd.read_csv(P / "member_summary.csv")
    cpi = pd.read_csv(P / "cpi_monthly.csv")
    sent = pd.read_csv(P / "statement_sentences_scored.csv")

    # ---------------- meetings + tone ----------------
    mt = meetings.merge(tone[["meeting_no", "tone_score", "tone_change", "min_tone_score", "top_words",
                              "res_hawkish_count", "res_dovish_count", "res_neutral_count"]],
                        on="meeting_no", how="left")
    latest = mt[mt.meeting_type != "special"].iloc[-1]
    prev = mt[mt.meeting_type != "special"].iloc[-2]
    # example sentences for the latest meeting (most hawkish / dovish points)
    ls = sent[(sent.meeting_no == latest.meeting_no) & (sent.doc_type == "resolution")]
    ex_h = ls.sort_values("hawk_points", ascending=False).head(3)[["text", "hawk_hits"]]
    ex_d = ls.sort_values("dove_points", ascending=False).head(2)[["text", "dove_hits"]]

    # wallet example for the home card: Rs 50 lakh, 20 years, home loan
    hl = params["home_loan_outstanding"]
    base_rate = sec[(sec.sector == "Housing") & (sec.rate_type == "lending_outstanding")].sort_values("month").rate.iloc[-1]
    chg = latest.change_bps / 100
    base_emi = emi(5_000_000, base_rate, 20)
    emi_range = [emi(5_000_000, base_rate + chg * hl[k] / 100, 20) - base_emi for k in ("low", "typical", "high")]

    data_through = {"meetings": latest.decision_date, "bank_rates": br.month.max(), "cpi": cpi.month.max(),
                    "forecast_actuals": fe.made_on.max()}
    write("summary", {
        "generated_on": str(date.today()),
        "latest_meeting": {k: latest[k] for k in ["meeting_no", "decision_date", "decision", "change_bps",
                                                  "repo_before", "repo_after", "stance", "governor", "vote_for",
                                                  "vote_against", "tone_score", "tone_change", "top_words"]},
        "previous_tone": prev.tone_score,
        "example_sentences": {"hawkish": records(ex_h), "dovish": records(ex_d)},
        "wallet_example": {"loan": 5_000_000, "years": 20, "rate_now": base_rate,
                           "emi_now": round(base_emi), "emi_change_low_typical_high": [round(x) for x in emi_range],
                           "passthrough": hl},
        "data_through": data_through,
        "forecast_headline": records(summ[(summ.cut == "by horizon") & (summ.horizon == "1 quarter ahead")]
                                     [["source", "variable", "n", "mean_error", "mae"]]),
        "fd_example": {"amount": 500000, "years": 1, "rate_now": float(br[(br.rate_type == "deposit_fresh") & (br.bank_group == "all_scb")].sort_values("month").rate.iloc[-1]),
                       "passthrough": params["fd_fresh"]},
        "repo_recent": records(repo[repo.month >= "2021-01-01"]),
    })

    # ---------------- tone page ----------------
    vote_matrix = votes[votes.resolution_kind == "rate"][["meeting_no", "decision_date", "member_name",
                                                          "vote", "magnitude_bps", "supports_decision"]]
    write("tone", {
        "timeline": records(mt[["meeting_no", "decision_date", "meeting_type", "decision", "change_bps",
                                "repo_after", "stance", "governor", "tone_score", "tone_change", "min_tone_score",
                                "top_words", "res_hawkish_count", "res_dovish_count", "res_neutral_count",
                                "vote_for", "vote_against"]]),
        "tests": tests,
        "members": records(members),
        "votes": records(vote_matrix),
        "lexicon": {k: v for k, v in lex.items() if not k.startswith("_")},
        "lexicon_about": lex.get("_about"),
    })

    # ---------------- wallet page ----------------
    br2 = br[br.month >= "2016-04-01"]
    wide = br2.pivot_table(index="month", columns=["rate_type", "bank_group"], values="rate")
    wide.columns = [f"{a}__{b}" for a, b in wide.columns]
    series = repo.set_index("month").join(wide, how="outer").reset_index()
    housing = sec[sec.sector == "Housing"].pivot_table(index="month", columns="rate_type", values="rate")
    housing.columns = [f"housing_{c}" for c in housing.columns]
    series = series.merge(housing.reset_index(), on="month", how="left")
    fresh3 = br2[(br2.rate_type == "lending_fresh")].sort_values("month")
    fresh3["avg3"] = fresh3.groupby("bank_group").rate.transform(lambda s: s.rolling(3).mean())
    f3 = fresh3.pivot_table(index="month", columns="bank_group", values="avg3")
    f3.columns = [f"lending_fresh_3m__{c}" for c in f3.columns]
    series = series.merge(f3.reset_index(), on="month", how="left")
    write("wallet", {
        "series": records(series),
        "cycles": records(pd.read_csv(P / "rate_cycles.csv")),
        "transmission": records(tr),
        "benchmark_shares": records(shares),
        "calculator": params,
        "latest_rates": {"home_loan_outstanding": base_rate,
                         "home_loan_fresh": sec[(sec.sector == "Housing") & (sec.rate_type == "lending_fresh")]
                         .sort_values("month").rate.iloc[-1],
                         "fd_fresh_all": br[(br.rate_type == "deposit_fresh") & (br.bank_group == "all_scb")]
                         .sort_values("month").rate.iloc[-1],
                         "repo": latest.repo_after, "as_of": br.month.max(),
                         "housing_as_of": sec[sec.sector == "Housing"].month.max()},
    })

    # ---------------- forecast page ----------------
    rbi = fe[fe.source == "RBI"].copy()
    rbi["abs_error"] = rbi.error.abs()
    misses = rbi.sort_values("abs_error", ascending=False).groupby("variable").head(10).copy()
    misses["context"] = [MISS_CONTEXT.get((v, p.split(":")[1])) for v, p in zip(misses.variable, misses.target_period)]
    ex_covid = rbi[~rbi.era.str.startswith("COVID")].groupby("variable").error.agg(
        mae=lambda e: e.abs().mean(), mean_error="mean", n="size").reset_index()
    write("forecasts", {
        "errors": records(fe.drop(columns=["source_sentence"], errors="ignore")),
        "sentences": records(rbi[["made_on", "variable", "target_period", "source_sentence"]]),
        "summary": records(summ),
        "excluding_covid": records(ex_covid),
        "head_to_head": records(h2h),
        "biggest_misses": records(misses.drop(columns=["source_sentence"])),
        "gdp_revisions": records(rev),
        "cpi_monthly": records(cpi),
    })

    write("meta", {"data_through": data_through, "generated_on": str(date.today()),
                   "counts": {"meetings": int((meetings.meeting_type != "special").sum()),
                              "sentences": int(len(sent)), "rbi_forecasts": int((fe.source == "RBI").sum()),
                              "spf_forecasts": int((fe.source == "SPF").sum()),
                              "bank_rate_rows": int(len(br))}})


if __name__ == "__main__":
    main()
