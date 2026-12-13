r"""
Step 15 - Does the tone decoder tell us anything? (and how accurate is it?)

Plain words:
 A. Accuracy: compare the word-list label with Anjali's hand labels (200 sentences).
 B. Next decision: after a hawkish-sounding meeting, did RBI hike (or at least not
    cut) at the NEXT meeting more often than after a dovish-sounding one?
 C. Turning points: before each new rate cycle started, was tone already moving
    in that direction?
 D. Extra information: does tone still help predict the next move once we already
    know RBI's stated stance and the latest CPI inflation? (simple regression)
 E. Members: how often each member dissented, and how hawkish their own statements
    sounded compared with the committee average.

Outputs: data/processed/tone_tests.json, tone_next_decision.csv, member_summary.csv,
         label_accuracy.csv (if labels exist)
"""
import json

import numpy as np
import pandas as pd

from common import MANUAL, PROCESSED, get_logger

log = get_logger("15_tone_tests")
STANCE_CODE = {"accommodative": -1, "neutral": 0, "accommodative, focus on withdrawal": 0.5,
               "withdrawal of accommodation": 1, "calibrated tightening": 1}


def cohen_kappa(a, b):
    labels = sorted(set(a) | set(b))
    n = len(a)
    po = np.mean([x == y for x, y in zip(a, b)])
    pe = sum((list(a).count(l) / n) * (list(b).count(l) / n) for l in labels)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def label_accuracy(out):
    path = MANUAL / "hand_labels.xlsx"
    if not path.exists():
        return
    lab = pd.read_excel(path, sheet_name="label_these_200")
    lab = lab[lab.your_label.isin(["hawkish", "dovish", "neutral"])]
    if len(lab) < 20:
        log.warning("Only %d hand labels so far - skipping accuracy", len(lab))
        out["accuracy"] = {"n_labelled": int(len(lab)), "status": "waiting for labels"}
        return
    sc = pd.read_csv(PROCESSED / "statement_sentences_scored.csv")[["text", "label_auto", "hawk_hits", "dove_hits"]]
    m = lab.merge(sc.drop_duplicates("text"), left_on="sentence", right_on="text", how="left")
    m["agree"] = m.your_label == m.label_auto
    conf = pd.crosstab(m.your_label, m.label_auto, rownames=["hand label"], colnames=["word list"])
    per = []
    for c in ["hawkish", "dovish", "neutral"]:
        tp = ((m.label_auto == c) & (m.your_label == c)).sum()
        per.append({"label": c, "precision": round(tp / max((m.label_auto == c).sum(), 1), 2),
                    "recall": round(tp / max((m.your_label == c).sum(), 1), 2),
                    "n_hand": int((m.your_label == c).sum())})
    m.to_csv(PROCESSED / "label_accuracy.csv", index=False)
    draft_col = [c for c in lab.columns if str(c).startswith("draft_label_AI")]
    flag = pd.read_excel(path, sheet_name="READ_ME_FIRST", header=None)
    reviewed = str(flag.iloc[0, 1]).strip().upper() == "YES" if flag.shape[1] > 1 else True
    n_changed = int((lab[draft_col[0]] != lab.your_label).sum()) if draft_col else None
    out["accuracy"] = {"n_labelled": int(len(m)), "accuracy": round(m.agree.mean(), 3),
                       "label_source": ("hand-labelled by the author" if not draft_col else
                                        "drafted by an AI assistant, reviewed and corrected by the author" if reviewed else
                                        "labelled by an AI assistant, not yet reviewed by a person"),
                       "human_reviewed": bool(reviewed or not draft_col),
                       "n_changed_in_review": n_changed if reviewed else None,
                       "kappa_vs_hand": round(cohen_kappa(m.your_label, m.label_auto), 3),
                       # the costly mistake: calling a hawkish sentence dovish or the reverse
                       "opposite_direction_rate": round((((m.your_label == "hawkish") & (m.label_auto == "dovish")) |
                                                         ((m.your_label == "dovish") & (m.label_auto == "hawkish"))).mean(), 3),
                       "missed_as_neutral_rate": round(((m.your_label != "neutral") & (m.label_auto == "neutral")).mean(), 3),
                       "per_class": per, "confusion": conf.to_dict()}
    try:
        two = pd.read_excel(path, sheet_name="second_labeller")
        two = two[two.your_label.isin(["hawkish", "dovish", "neutral"])].merge(
            lab[["id", "your_label"]], on="id", suffixes=("_2", "_1"))
        if len(two) >= 20:
            out["accuracy"]["inter_rater"] = {"n": int(len(two)),
                                              "agreement": round((two.your_label_1 == two.your_label_2).mean(), 3),
                                              "kappa": round(cohen_kappa(two.your_label_1, two.your_label_2), 3)}
    except ValueError:
        pass
    log.info("Hand-label accuracy: %s", out["accuracy"].get("accuracy"))


def latest_cpi_before(date, cpi):
    # CPI for month m is released ~12th of month m+1; use what was public on the decision date
    d = pd.Timestamp(date)
    avail = cpi[cpi.month + pd.DateOffset(months=1, days=11) <= d]
    return avail.inflation.iloc[-1] if len(avail) else np.nan


def ols(y, X):
    X = np.column_stack([np.ones(len(y))] + X)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    r2 = 1 - resid.var() / y.var()
    return beta, r2


def main():
    out = {}
    label_accuracy(out)
    t = pd.read_csv(PROCESSED / "tone_scores.csv").sort_values("decision_date").reset_index(drop=True)
    t["next_decision"] = t.decision.shift(-1)
    t["next_change_bps"] = t.change_bps.shift(-1)
    t["tone_bucket"] = pd.cut(t.tone_score, [-1, -0.1, 0.1, 1], labels=["dovish (< -0.10)",
                                                                       "neutral (-0.10 to 0.10)",
                                                                       "hawkish (> 0.10)"])
    t["stance_code"] = t.stance.map(STANCE_CODE)
    try:
        cpi = pd.read_csv(PROCESSED / "cpi_monthly.csv", parse_dates=["month"])
        t["cpi_latest"] = t.decision_date.map(lambda d: latest_cpi_before(d, cpi))
    except FileNotFoundError:
        t["cpi_latest"] = np.nan
    t.to_csv(PROCESSED / "tone_next_decision.csv", index=False)
    v = t.dropna(subset=["next_decision"])

    # B. contingency + rank correlation
    tab = pd.crosstab(v.tone_bucket, v.next_decision)
    out["next_decision_table"] = {str(k): {kk: int(vv) for kk, vv in row.items()} for k, row in tab.iterrows()}
    out["spearman_tone_vs_next_change"] = round(v.tone_score.corr(v.next_change_bps, method="spearman"), 3)
    out["spearman_tone_vs_same_meeting_change"] = round(t.tone_score.corr(t.change_bps, method="spearman"), 3)

    # C. turning points
    cyc = pd.read_csv(PROCESSED / "rate_cycles.csv")
    tp = []
    for c in cyc.itertuples():
        i = t.index[t.decision_date == c.first_move]
        if not len(i) or i[0] < 4:
            continue
        i = i[0]
        before = t.loc[i - 1, "tone_score"]
        earlier = t.loc[i - 4:i - 2, "tone_score"].mean()
        moved = before - earlier
        right_way = (moved > 0) if c.type == "tightening" else (moved < 0)
        tp.append({"cycle": c.cycle, "type": c.type, "tone_meeting_before": round(before, 3),
                   "tone_avg_2_to_4_before": round(earlier, 3), "tone_shift": round(moved, 3),
                   "shift_in_direction_of_next_cycle": bool(right_way)})
    out["turning_points"] = tp

    # D. does tone add information beyond stance and CPI?
    d = v.dropna(subset=["stance_code", "cpi_latest"])
    if len(d) > 20:
        y = d.next_change_bps.values.astype(float)
        b_full, r2_full = ols(y, [d.tone_score.values, d.stance_code.values, d.cpi_latest.values])
        _, r2_base = ols(y, [d.stance_code.values, d.cpi_latest.values])
        rng = np.random.default_rng(42)
        boots = []
        for _ in range(2000):
            k = rng.integers(0, len(d), len(d))
            bb, _ = ols(y[k], [d.tone_score.values[k], d.stance_code.values[k], d.cpi_latest.values[k]])
            boots.append(bb[1])
        out["regression_next_change_bps"] = {
            "n_meetings": int(len(d)), "coef_tone_bps_per_0_1": round(b_full[1] / 10, 1),
            "coef_tone_95ci_per_0_1": [round(x / 10, 1) for x in np.percentile(boots, [2.5, 97.5])],
            "r2_stance_cpi_only": round(r2_base, 3), "r2_with_tone": round(r2_full, 3),
            "reading": "coefficient = extra bps of next-meeting change for a +0.1 higher tone score, "
                       "holding stance and latest CPI fixed"}

    # E. members
    votes = pd.read_csv(PROCESSED / "member_votes.csv")
    rate = votes[votes.resolution_kind == "rate"]
    mt = pd.read_csv(PROCESSED / "member_tone.csv")
    avg = mt.groupby("meeting_no").tone_score.transform("mean")
    mt["tone_vs_committee"] = mt.tone_score - avg
    ms = rate.groupby("member_name").agg(meetings=("meeting_no", "nunique"),
                                         dissents=("supports_decision", lambda s: int((~s).sum())),
                                         first=("decision_date", "min"), last=("decision_date", "max"))
    ms = ms.join(mt.groupby("member_name").agg(avg_tone=("tone_score", "mean"),
                                               tone_vs_committee=("tone_vs_committee", "mean")).round(3))
    ms["dissent_rate"] = (ms.dissents / ms.meetings).round(2)
    ms.reset_index().sort_values("first").to_csv(PROCESSED / "member_summary.csv", index=False)

    (PROCESSED / "tone_tests.json").write_text(json.dumps(out, indent=2, default=str))
    log.info("Tone tests: %s", json.dumps({k: out[k] for k in out if k != "accuracy"}, default=str)[:1500])


if __name__ == "__main__":
    main()
