r"""
Step 12 - Score the tone of every MPC sentence and meeting.

Plain words: each sentence gets +1 hawkish points or +1 dovish points for every
matching phrase / rule in config/tone_lexicon.json. More hawkish points ->
'hawkish', more dovish -> 'dovish', a tie or none -> 'neutral'.

Meeting tone score = (hawkish - dovish) / all scored sentences, between -1 and +1.
  +1 = every sentence hawkish, -1 = every sentence dovish.
Computed separately for the resolution (the committee's joint statement) and for
the minutes (members' own statements), plus each member's own score.

Outputs:
  data/processed/statement_sentences_scored.csv   (sentence-level labels + matched words)
  data/processed/tone_scores.csv                  (one row per meeting)
  data/processed/member_tone.csv                  (member x meeting)
"""
import json
import re

import pandas as pd

from common import ROOT, PROCESSED, get_logger

log = get_logger("12_tone")
LEX = json.loads((ROOT / "config" / "tone_lexicon.json").read_text(encoding="utf-8"))


def has(text, word):
    # word stems like "accelerat" match accelerate/acceleration; phrases match as written
    return re.search(r"\b" + re.escape(word), text) is not None


def negated(text, word):
    m = re.search(r"\b" + re.escape(word), text)
    if not m:
        return False
    before = text[max(0, m.start() - 30): m.start()].split()[-3:]
    return any(n in before for n in LEX["negations"])


def score_sentence(s):
    t = s.lower()
    hits_h, hits_d = [], []
    for p in LEX["policy_hawkish"]:
        if has(t, p) and not negated(t, p):
            hits_h.append(p)
    for p in LEX["policy_dovish"]:
        if has(t, p) and not negated(t, p):
            hits_d.append(p)
    infl = any(has(t, w) for w in LEX["topic_inflation"])
    grow = any(has(t, w) for w in LEX["topic_growth"])
    ups = [w for w in LEX["up"] if has(t, w) and not negated(t, w)]
    downs = [w for w in LEX["down"] if has(t, w) and not negated(t, w)]
    if infl and ups:
        hits_h.append("inflation+" + ups[0])
    if infl and downs:
        hits_d.append("inflation-" + downs[0])
    if grow and downs and not infl:
        hits_d.append("growth-" + downs[0])
    if grow and ups and not infl:
        hits_h.append("growth+" + ups[0])
    h, d = len(hits_h), len(hits_d)
    label = "hawkish" if h > d else "dovish" if d > h else "neutral"
    return label, h, d, "; ".join(hits_h), "; ".join(hits_d)


def tone(df):
    n = len(df)
    h = (df.label_auto == "hawkish").sum()
    d = (df.label_auto == "dovish").sum()
    return pd.Series({"n_sentences": n, "hawkish_count": h, "dovish_count": d,
                      "neutral_count": n - h - d, "tone_score": round((h - d) / n, 4) if n else None})


def top_words(df, k=5):
    words = []
    for col in ("hawk_hits", "dove_hits"):
        for x in df[col].dropna():
            words += [w.strip() for w in str(x).split(";") if w.strip()]
    s = pd.Series(words).value_counts().head(k) if words else pd.Series(dtype=int)
    return "; ".join(f"{w} ({c})" for w, c in s.items())


def main():
    s = pd.read_csv(PROCESSED / "statement_sentences.csv")
    scored = s.text.apply(score_sentence)
    s["label_auto"] = [x[0] for x in scored]
    s["hawk_points"] = [x[1] for x in scored]
    s["dove_points"] = [x[2] for x in scored]
    s["hawk_hits"] = [x[3] for x in scored]
    s["dove_hits"] = [x[4] for x in scored]
    s.to_csv(PROCESSED / "statement_sentences_scored.csv", index=False)

    meetings = pd.read_csv(PROCESSED / "meetings.csv")
    res = s[s.doc_type == "resolution"].groupby("meeting_no").apply(tone, include_groups=False)
    mins = s[s.doc_type == "minutes"].groupby("meeting_no").apply(tone, include_groups=False)
    t = res.add_prefix("res_").join(mins.add_prefix("min_"), how="outer")
    t["top_words"] = s[s.doc_type == "resolution"].groupby("meeting_no").apply(top_words, include_groups=False)
    t = meetings[["meeting_no", "decision_date", "decision", "change_bps", "stance", "governor"]] \
        .merge(t, left_on="meeting_no", right_index=True, how="inner")
    t["tone_score"] = t.res_tone_score
    t["tone_change"] = t.tone_score.diff().round(4)
    t.to_csv(PROCESSED / "tone_scores.csv", index=False)

    mt = s[s.doc_type == "minutes"].groupby(["meeting_no", "member_name"]).apply(tone, include_groups=False).reset_index()
    mt.to_csv(PROCESSED / "member_tone.csv", index=False)
    log.info("Sentence labels: %s", s.label_auto.value_counts().to_dict())
    log.info("Tone scores for %d meetings; range %.2f to %.2f", len(t), t.tone_score.min(), t.tone_score.max())


if __name__ == "__main__":
    main()
