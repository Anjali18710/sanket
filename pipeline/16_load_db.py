r"""
Step 16 - Load everything into the Supabase PostgreSQL database, then build the
SQL views and check that SQL and Python give the same answers.

Plain words: the CSV files in data/processed are the 'clean' data. This script
(1) recreates the tables (sql/schema.sql), (2) inserts the rows, (3) creates the
analysis views (sql/views.sql), (4) compares two key results computed in SQL with
the same results computed in pandas. If they disagree, it stops with an error.

Run:  .venv\Scripts\python pipeline\16_load_db.py
"""
import sys

import numpy as np
import pandas as pd
from psycopg2.extras import execute_values

from common import ROOT, PROCESSED, MANUAL, get_logger
from db import connect

log = get_logger("16_load_db")


def none_if_nan(v):
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return float(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


def insert(cur, table, df, cols):
    rows = [tuple(none_if_nan(v) for v in r) for r in df[cols].itertuples(index=False)]
    execute_values(cur, f"insert into sanket.{table} ({', '.join(cols)}) values %s", rows, page_size=1000)
    log.info("%-20s %6d rows", table, len(rows))


def main():
    P = PROCESSED
    meetings = pd.read_csv(P / "meetings.csv")
    meetings["minutes_prid"] = meetings.minutes_prid.astype("Int64")
    votes = pd.read_csv(P / "member_votes.csv").drop_duplicates(["meeting_no", "member_name", "resolution_kind"])
    sent = pd.read_csv(P / "statement_sentences_scored.csv")
    sent.insert(0, "sentence_id", range(1, len(sent) + 1))
    sent["label_manual"] = None
    lab_path = MANUAL / "hand_labels.xlsx"
    if lab_path.exists():
        lab = pd.read_excel(lab_path, sheet_name="label_these_200")
        lab = lab[lab.your_label.isin(["hawkish", "dovish", "neutral"])].drop_duplicates("sentence")
        sent["label_manual"] = sent.text.map(lab.set_index("sentence").your_label)
    tone = pd.read_csv(P / "tone_scores.csv").rename(columns={"res_hawkish_count": "hawkish_count",
                                                              "res_dovish_count": "dovish_count",
                                                              "res_neutral_count": "neutral_count",
                                                              "min_tone_score": "minutes_tone"})
    cycles = pd.read_csv(P / "rate_cycles.csv")
    fc = pd.concat([pd.read_csv(P / "forecasts_rbi.csv").assign(source="RBI"),
                    pd.read_csv(P / "forecasts_spf.csv").assign(source="SPF")], ignore_index=True) \
        .drop_duplicates(["source", "made_on", "variable", "target_period"])
    for c in ("forecast_low", "forecast_high", "source_sentence"):
        if c not in fc:
            fc[c] = None
    cpi = pd.read_csv(P / "cpi_monthly.csv").rename(columns={"index": "cpi_index"})
    fe = pd.read_csv(P / "forecast_errors.csv")

    with connect() as conn, conn.cursor() as cur:
        cur.execute((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))
        insert(cur, "meetings", meetings, ["meeting_no", "decision_date", "meeting_type", "decision", "repo_before",
                                           "repo_after", "change_bps", "stance", "governor", "vote_for",
                                           "vote_against", "resolution_prid", "minutes_prid"])
        insert(cur, "member_votes", votes, ["meeting_no", "member_name", "resolution_kind", "vote",
                                            "magnitude_bps", "supports_decision"])
        insert(cur, "statement_sentences", sent, ["sentence_id", "meeting_no", "doc_type", "member_name",
                                                  "sentence_no", "text", "label_auto", "label_manual",
                                                  "hawk_hits", "dove_hits"])
        insert(cur, "tone_scores", tone, ["meeting_no", "hawkish_count", "dovish_count", "neutral_count",
                                          "tone_score", "minutes_tone", "top_words"])
        insert(cur, "policy_rates", pd.read_csv(P / "policy_rates.csv"), ["month", "repo_rate"])
        insert(cur, "bank_rates", pd.read_csv(P / "bank_rates.csv"), ["month", "bank_group", "rate_type", "rate"])
        insert(cur, "benchmark_shares", pd.read_csv(P / "benchmark_shares.csv"),
               ["month", "bank_group", "benchmark", "share_pct"])
        insert(cur, "rate_cycles", cycles, ["cycle", "type", "first_move", "last_move", "total_bps", "n_moves"])
        insert(cur, "forecasts", fc, ["source", "made_on", "variable", "target_period", "forecast_value",
                                      "forecast_low", "forecast_high", "source_sentence"])
        insert(cur, "actuals", pd.read_csv(P / "actuals.csv"), ["variable", "period", "base", "actual_value"])
        insert(cur, "cpi_monthly", cpi, ["month", "series", "cpi_index", "inflation"])
        insert(cur, "forecast_errors", fe, ["source", "made_on", "variable", "target_period", "horizon_q", "era",
                                            "forecast_value", "actual_value", "error"])
        cur.execute((ROOT / "sql" / "views.sql").read_text(encoding="utf-8"))

        # ---- SQL vs pandas cross-checks ----
        problems = []
        sql_tr = pd.read_sql("select * from sanket.v_transmission_6m", conn)
        py_tr = pd.read_csv(P / "transmission.csv").dropna(subset=["passthrough_pct_6m"])
        m = py_tr.merge(sql_tr, on=["cycle", "rate_type", "bank_group"], how="inner")
        diff = (m.passthrough_pct_6m - m.passthrough_pct.astype(float)).abs().max() if len(m) else 0
        if len(m) == 0 or diff > 0.15:
            problems.append(f"transmission SQL vs pandas: {len(m)} matched rows, max diff {diff}")
        sql_acc = pd.read_sql("select source, variable, sum(n) n, round(sum(mae*n)/sum(n),2) mae "
                              "from sanket.v_forecast_accuracy group by 1,2", conn)
        py_acc = fe.groupby(["source", "variable"]).error.apply(lambda e: round(e.abs().mean(), 2)).reset_index(name="mae_py")
        a = sql_acc.merge(py_acc, on=["source", "variable"])
        if (a.mae.astype(float) - a.mae_py).abs().max() > 0.011:
            problems.append(f"forecast MAE SQL vs pandas differ: {a.to_dict('records')}")
        for name, ok, detail in [("sql_matches_pandas_transmission", not any("transmission" in p for p in problems),
                                  f"{len(m)} rows compared"),
                                 ("sql_matches_pandas_forecast_mae", not any("MAE" in p for p in problems),
                                  a.to_json(orient="records"))]:
            cur.execute("insert into sanket.data_checks (check_name, passed, detail) values (%s,%s,%s)",
                        (name, ok, detail))
        if problems:
            for p in problems:
                log.error("CHECK FAILED - %s", p)
            conn.commit()
            sys.exit(1)
        log.info("SQL and pandas agree (%d transmission rows, %d accuracy rows). Database ready.", len(m), len(a))


if __name__ == "__main__":
    main()
