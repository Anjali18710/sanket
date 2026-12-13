r"""
Step 7 - Extract RBI's own inflation and GDP forecasts from each resolution.

Plain words: every resolution says things like "CPI inflation is projected at
5.2 per cent for 2026-27, with Q3 at 5.6 per cent and Q4 at 5.3 per cent".
This finds those sentences and turns them into rows:
  meeting, variable (CPI / GDP), target period (e.g. Q3:2026-27), forecast value.
Ranges like "4.5-4.8 per cent" are stored as low/high and the midpoint is used.
Sentences that look backwards ("was projected in June") are ignored.

Every extracted number is checked: it must literally appear in its source
sentence. The source sentence is saved next to each row so anyone can audit it.

Output: data/processed/forecasts_rbi.csv
"""
import re

import pandas as pd

from common import INTERIM, PROCESSED, get_logger

log = get_logger("07_rbi_forecasts")

FY = r"20\d\d-\d\d"
PER = rf"(?:(?:Q[1-4]|H[12])(?::\s?{FY})?|{FY})"
VAL = r"(-?\d+(?:\.\d+)?)(?:\s*(?:-|–|to)\s*(-?\d+(?:\.\d+)?))?\s*per\s*cent"
BACKWARD = re.compile(r"\b(was|were|had been|had) projected|resolution of .{0,40}projected|in the mpc.s .{0,40}resolution|"
                      r"previous|last (policy|meeting|resolution)|earlier projection|as against|"
                      r"\bactual\b|\boutcome\b|outturn|overshot|undershot|turned out|was (largely|broadly|marginally)",
                      re.I)


def clean(s):
    s = s.replace("(-)", "-").replace("(+)", "").replace("–", "-")
    s = re.sub(r"(?:the )?financial year (20\d\d-\d\d)", r"\1", s)
    for word, code in (("first half", "H1"), ("second half", "H2"), ("first quarter", "Q1"),
                       ("second quarter", "Q2"), ("third quarter", "Q3"), ("fourth quarter", "Q4")):
        s = re.sub(rf"(?:the )?{word}", code, s)
    s = re.sub(r"(Q[1-4]|H[12]) of (20\d\d-\d\d)", r"\1:\2", s)
    s = re.sub(r"(Q[1-4]|H[12]) of (?:the|this|the current) year", r"\1", s)
    s = re.sub(r"projected to be|is expected to be(?: negative)? at|is expected to be", "projected at", s)
    s = re.sub(r"\bat at\b", "at", s)
    s = re.sub(r"(Q[1-4]|H[12]) of the financial year", r"\1", s)
    s = re.sub(r"range between", "range of", s)
    s = re.sub(r"(\d)\s*-\s*(\d)", r"\1-\2", s)
    # "5.2 per cent to 4.6 per cent in H1" is a range; "6.1 per cent - 5.3 per cent in Q2" is a list
    s = re.sub(r"(\d+\.\d+)\s*per cent\s+to\s+(\d+\.\d+)\s*per cent", r"\1 to \2 per cent", s)
    s = re.sub(r"per cent\s+-\s+", "per cent; ", s)
    return " ".join(s.split())


def variable_of(s):
    low = s.lower()
    if "core" in low and "inflation" in low and "headline" not in low:
        return None
    if "gdp" in low or "gva" in low or "growth is projected" in low or "growth for" in low:
        if "inflation" in low and low.find("inflation") < low.find("g"):
            pass
        return "GDP"
    if "inflation" in low:
        return "CPI"
    return None


def fy_of(date):
    y, m = int(date[:4]), int(date[5:7])
    start = y if m >= 4 else y - 1
    return f"{start}-{str(start + 1)[2:]}"


def next_fy(fy):
    a = int(fy[:4]) + 1
    return f"{a}-{str(a + 1)[2:]}"


def period_ended(q, fy, made_on):
    start = int(fy[:4])
    end = {"Q1": f"{start}-06-30", "Q2": f"{start}-09-30", "Q3": f"{start}-12-31",
           "Q4": f"{start + 1}-03-31", "H1": f"{start}-09-30", "H2": f"{start + 1}-03-31"}[q]
    return made_on > end


def pairs(sentence, default_fy, made_on="2000-01-01"):
    """Return list of (period, low, high) found in one projection sentence."""
    s = clean(sentence)
    found = []
    # "Q1:2027-28 and Q2:2027-28 is projected at 5.8 per cent and 5.3 per cent, respectively"
    for m in re.finditer(rf"({PER})\s+and\s+({PER})\s+(?:is|are)\s+(?:projected\s+at|revised\s+\w+\s+to)\s+"
                         rf"(-?\d+(?:\.\d+)?)\s*per\s*cent\s+and\s+(-?\d+(?:\.\d+)?)\s*per\s*cent", s):
        taken_resp = (m.start(), m.end())
        found.append((m.start(), m.group(1), float(m.group(3)), float(m.group(3))))
        found.append((m.start() + 1, m.group(2), float(m.group(4)), float(m.group(4))))
    # "Q3 and Q4 at 6.5 per cent each"
    for m in re.finditer(rf"({PER})\s+and\s+({PER})\s+at\s+(-?\d+(?:\.\d+)?)\s*per\s*cent\s+each", s):
        taken_resp = (m.start(), m.end())
        found.append((m.start(), m.group(1), float(m.group(3)), float(m.group(3))))
        found.append((m.start() + 1, m.group(2), float(m.group(3)), float(m.group(3))))
    pats = [
        rf"for\s+({FY})\s+(?:is|has)\s+(?:\w+\s+){{0,3}}?(?:retained|revised)(?:(?!\.\s).){{0,90}}?\s+(?:at|to)\s+{VAL}(?!\s+(?:in|for)\s+(?:Q|H)[1-4])",
        rf"for\s+({FY})\s+[^.]{{0,40}}?at\s+{VAL}\s+has\s+been\s+retained",
        rf"(?:for|in)\s+(?:the\s+)?({PER})\s+(?:(?:is|are)\s+)?(?:now\s+)?(?:being\s+)?projected\s+at\s+{VAL}",
        rf"({PER})\s+(?:is|are)?\s*projected\s+at\s+{VAL}",
        rf"{VAL}\s+(?:for|in|during)\s+(?:the\s+)?({PER})",
        rf"({PER})\s*(?:,\s*)?at\s+{VAL}",
    ]
    taken = [(f[0], f[0] + 1) for f in found]
    if found:
        taken = [taken_resp]
    for k, p in enumerate(pats):
        for m in re.finditer(p, s):
            if any(a <= m.start() < b or a < m.end() <= b for a, b in taken):
                continue
            g = m.groups()
            if k == 4:
                low, high, per = g
            else:
                per, low, high = g
            taken.append((m.start(), m.end()))
            found.append((m.start(), per, float(low), float(high) if high else float(low)))
    found.sort()
    out, last_fy = [], default_fy
    explicit_fy_seen = bool(re.search(FY, s))
    # a bare FY in front of quarter list ("2022-23 is projected at 7.0 per cent with Q2 at ...")
    for _, per, low, high in found:
        fym = re.search(FY, per)
        if fym:
            last_fy = fym.group(0)
            if re.fullmatch(FY, per):
                out.append((f"FY:{last_fy}", low, high))
                continue
        q = re.match(r"(Q[1-4]|H[12])", per).group(1)
        fy_use = last_fy
        if not fym and not explicit_fy_seen and period_ended(q, fy_use, made_on):
            fy_use = next_fy(fy_use)   # e.g. 'H1' said in February means next year's H1
            last_fy = fy_use
        out.append((f"{q}:{fy_use}", low, high))
    return out


def split_sents(text):
    t = " ".join(text.split())
    t = re.sub(r"(\d)\.(\d)", r"\1<D>\2", t)
    return [x.replace("<D>", ".") for x in re.split(r"(?<=[.])\s+(?=[A-Z])", t)]


def main():
    docs = pd.read_csv(INTERIM / "mpc_docs.csv")
    meetings = pd.read_csv(PROCESSED / "meetings.csv")
    rows, problems = [], []
    for mt in meetings[meetings.meeting_type != "special"].itertuples():
        text = docs[docs.prid == mt.resolution_prid].text.iloc[0]
        fy = fy_of(mt.decision_date)
        current_var = None
        for sent in split_sents(text):
            low = sent.lower()
            if not re.search(r"projected|projection|(?:is|are) (?:now )?revised|is retained|expected to", low):
                current_var = variable_of(sent) or current_var
                continue
            if BACKWARD.search(sent) or "excluding the impact of hra" in low or "core inflation" in low:
                continue
            var = variable_of(sent) or current_var
            if var is None:
                continue
            for period, lo, hi in pairs(sent, fy, mt.decision_date):
                c = clean(sent)
                for v in (lo, hi):
                    if f"{v:g}" not in c and f"{v}" not in c and f"{v:.1f}" not in c:
                        problems.append(f"{mt.decision_date}: value {v} not found in its sentence")
                rows.append({"meeting_no": mt.meeting_no, "made_on": mt.decision_date,
                             "variable": var, "target_period": period, "forecast_low": lo,
                             "forecast_high": hi, "forecast_value": round((lo + hi) / 2, 2),
                             "source": "RBI", "source_sentence": c[:600]})
            current_var = var
    f = pd.DataFrame(rows).drop_duplicates(["meeting_no", "variable", "target_period"], keep="first")
    # a "forecast" for a period that had already ended is an estimate, not a forecast
    ended = f.apply(lambda r: period_ended(r.target_period.split(":")[0].replace("FY", "H2"),
                                           r.target_period.split(":")[1], r.made_on), axis=1)
    log.info("Dropping %d rows whose target period had already ended", int(ended.sum()))
    f = f[~ended]
    f.to_csv(PROCESSED / "forecasts_rbi.csv", index=False)
    cov = f.groupby("variable").meeting_no.nunique().to_dict()
    log.info("RBI forecasts: %d rows; meetings covered: %s of %d", len(f), cov,
             (meetings.meeting_type != "special").sum())
    for p in problems:
        log.error("CHECK FAILED - %s", p)


if __name__ == "__main__":
    main()
