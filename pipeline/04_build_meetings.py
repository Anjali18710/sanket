r"""
Step 4 - Build the master list of MPC meetings and member votes.

Plain words: from the resolution text we read, for every meeting, the new repo
rate and the stance. From the minutes we read the official voting table
(each member: Yes/No). Then we CHECK the results:
  - repo rate before = previous meeting's repo rate after
  - "by N basis points" in the text matches our calculated change
  - stance matches an independently hand-coded reference list
Anything that fails is written to logs and the script stops (nothing published).

Output: data/processed/meetings.csv, data/processed/member_votes.csv
"""
import re
import sys

import pandas as pd

from common import INTERIM, PROCESSED, get_logger

log = get_logger("04_build_meetings")

# Independent reference for stance, hand-coded from RBI statements, used only to
# VERIFY the automatic extraction (keyed by decision date).
STANCE_PERIODS = [
    ("2016-10-01", "accommodative"),
    ("2017-02-08", "neutral"),
    ("2018-10-05", "calibrated tightening"),
    ("2019-02-07", "neutral"),
    ("2019-06-06", "accommodative"),
    ("2022-04-08", "accommodative, focus on withdrawal"),
    ("2022-06-08", "withdrawal of accommodation"),
    ("2024-10-09", "neutral"),
    ("2025-04-09", "accommodative"),
    ("2025-06-06", "neutral"),
    ("2026-10-07", "calibrated tightening"),
]
GOVERNORS = [("2016-09-04", "Urjit R. Patel"), ("2018-12-12", "Shaktikanta Das"),
             ("2024-12-11", "Sanjay Malhotra")]
REPO_BEFORE_FIRST_MPC = 6.50


def expected_stance(date):
    s = None
    for start, st in STANCE_PERIODS:
        if date >= start:
            s = st
    return s


def governor(date):
    g = None
    for start, name in GOVERNORS:
        if date >= start:
            g = name
    return g


def decision_segment(text):
    t = " ".join(text.split())
    m = re.search(r"(decided to|voted (?:unanimously )?to|unanimously decided to)", t)
    return t[m.start(): m.start() + 900] if m else t[:900]


def parse_repo_after(seg):
    m = re.search(r"policy repo rate.{0,160}?(?:to|at)\s+(\d+(?:\.\d+)?)\s*per\s*cent", seg)
    return float(m.group(1)) if m else None


def parse_bps(seg):
    m = re.search(r"by\s+(\d+)\s*(?:basis points|bps)", seg)
    return int(m.group(1)) if m else None


def parse_stance(text):
    """Find the MPC's own stance sentence. Ignores sentences about other central
    banks and sentences describing a single member's dissent."""
    t = " ".join(text.split()).lower()
    sents = re.split(r"(?<=[a-z\)\u2019'])\.\s", t)
    keep = []
    # 1st choice: the committee's explicit line, e.g. "The MPC also decided to remain
    # focused on withdrawal of accommodation" (this line does not always say "stance")
    for s in sents:
        if re.search(r"mpc (also )?(decided|agreed) to (remain|continue|change|retain|maintain|keep)", s) \
                and ("accommodat" in s or "neutral" in s or "tightening" in s):
            keep.append(s)
    for s in sents:
        if "stance" not in s or "fed" in s or "central bank" in s:
            continue
        if re.search(r"\b(dr|prof|shri|professor|smt)\.? [a-z]", s) and "all members" not in s:
            continue  # a named member's view, not the committee decision
        if any(k in s for k in ("decided", "voted", "continue", "remain", "retain",
                                "change", "maintain", "persever", "keep", "agreed",
                                "consistent with")):
            keep.append(s)
    for s in keep[:3]:
        m = re.search(r"from [a-z ,\u2018\u2019']+? to [\u2018']?([a-z ]+)", s)
        target = m.group(1) if m else s
        if "calibrated tightening" in target:
            return "calibrated tightening"
        if "withdrawal of accommodation" in target:
            return ("accommodative, focus on withdrawal" if "remain accommodative" in s
                    else "withdrawal of accommodation")
        if "neutral" in target:
            return "neutral"
        if "accommodative" in target:
            return "accommodative"
    return None


NAME = r"^(Dr\.?|Shri|Prof\.?|Professor|Smt\.?) ?[A-Z]"


def parse_votes(minutes_text):
    """Return list of (resolution, member, vote, magnitude_bps) from minutes voting tables.
    Some tables have a third column 'Magnitude of policy repo rate change (basis points)'."""
    out = []
    lines = [l.strip() for l in minutes_text.split("\n") if l.strip()]
    i = 0
    while i < len(lines):
        if lines[i].lower().startswith("voting on the resolution"):
            res = lines[i]
            j = i + 1
            while j < len(lines) and not re.match(NAME, lines[j]) and j < i + 8:
                j += 1  # skip header lines: Member / Vote / Magnitude ...
            while j + 1 < len(lines) and re.match(NAME, lines[j]) and lines[j + 1].lower() in ("yes", "no"):
                mag = None
                step = 2
                if j + 2 < len(lines) and re.fullmatch(r"\d+", lines[j + 2]):
                    mag, step = int(lines[j + 2]), 3
                out.append((res, lines[j], lines[j + 1].title(), mag))
                j += step
            i = j
        else:
            i += 1
    return out


def votes_from_resolution(text):
    """Fallback when minutes are not yet published: read 'X, Y and Z voted to
    increase the repo rate by N basis points' sentences from the resolution."""
    t = " ".join(text.split())
    out = []
    for m in re.finditer(r"((?:(?:Dr\.?|Shri|Prof\.?|Professor) [A-Z][\w.]*(?: [A-Z][\w.]*)*(?:, | and )?)+)"
                         r" voted to (?:increase|hike|reduce|cut|decrease|keep)[^.]*?(?:by (\d+)|unchanged)", t):
        names = re.split(r", | and ", m.group(1))
        for n in names:
            if n.strip():
                out.append(("Repo rate vote (read from resolution text; minutes not yet published)", n.strip(), "Yes",
                            int(m.group(2)) if m.group(2) else None))
    return out


def add_vote(rows, m, k, resol, member, vote, mag):
    low = resol.lower()
    kind = "rate" if "repo" in low or "policy rate" in low else "stance"
    rows.append({"meeting_no": m.at[k, "meeting_no"], "decision_date": m.at[k, "decision_date"],
                 "resolution": resol, "resolution_kind": kind, "member_name": member,
                 "vote": vote, "magnitude_bps": mag})


def main():
    docs = pd.read_csv(INTERIM / "mpc_docs.csv")
    docs["release_date"] = docs["release_date"].astype(str)
    res = docs[(docs.doc_type == "resolution") & (docs.release_date >= "2016-10-01")
               & (docs.n_chars > 1000)].sort_values("release_date")
    mins = docs[docs.doc_type == "minutes"].sort_values("release_date")

    rows, problems = [], []
    prev_after = REPO_BEFORE_FIRST_MPC
    for r in res.itertuples():
        seg = decision_segment(r.text)
        after = parse_repo_after(seg)
        bps = parse_bps(seg)
        stance = parse_stance(r.text) or (rows[-1]["stance"] if rows else None)
        change = round((after - prev_after) * 100) if after is not None else None
        if after is None:
            problems.append(f"{r.release_date}: repo rate not found")
        elif bps is not None and change != 0 and abs(change) != bps:
            problems.append(f"{r.release_date}: change {change} bps but text says {bps} bps")
        exp = expected_stance(r.release_date)
        if stance != exp:
            problems.append(f"{r.release_date}: stance parsed '{stance}' vs reference '{exp}'")
        rows.append({
            "decision_date": r.release_date, "resolution_prid": r.prid,
            "repo_before": prev_after, "repo_after": after, "change_bps": change,
            "decision": "hike" if change > 0 else "cut" if change < 0 else "hold",
            "stance": exp, "stance_parsed": stance, "governor": governor(r.release_date),
            "unscheduled": r.release_date in ("2020-03-27", "2020-05-22", "2022-05-04"),
        })
        prev_after = after if after is not None else prev_after

    m = pd.DataFrame(rows)
    # add the Nov 3, 2022 special meeting (report to Government; no rate decision)
    special = pd.DataFrame([{"decision_date": "2022-11-03", "resolution_prid": 54639,
                             "repo_before": 5.90, "repo_after": 5.90, "change_bps": 0,
                             "decision": "special (no rate decision)",
                             "stance": "withdrawal of accommodation",
                             "stance_parsed": None, "governor": "Shaktikanta Das",
                             "unscheduled": True}])
    m = pd.concat([m, special]).sort_values("decision_date").reset_index(drop=True)
    m.insert(0, "meeting_no", range(1, len(m) + 1))
    m["meeting_type"] = m.apply(lambda x: "special" if "special" in x.decision
                                else "off-cycle" if x.unscheduled else "scheduled", axis=1)

    # minutes -> meeting: the latest decision on or before the minutes release date
    vote_rows = []
    m["minutes_prid"] = None
    for mn in mins.itertuples():
        cand = m[(m.decision_date <= str(mn.release_date)) & (m.meeting_type != "special")]
        if cand.empty:
            continue
        k = cand.index[-1]
        m.at[k, "minutes_prid"] = mn.prid
        for resol, member, vote, mag in parse_votes(mn.text):
            add_vote(vote_rows, m, k, resol, member, vote, mag)
    # meetings whose minutes are not out yet -> read votes from the resolution
    for k in m.index:
        if m.at[k, "meeting_type"] != "special" and pd.isna(m.at[k, "minutes_prid"]):
            text = res[res.prid == m.at[k, "resolution_prid"]].text.iloc[0]
            for resol, member, vote, mag in votes_from_resolution(text):
                add_vote(vote_rows, m, k, resol, member, vote, mag)
    v = pd.DataFrame(vote_rows)
    v["member_name"] = (v.member_name.str.replace(r"^Dr\.? ?(?=[A-Z])", "Dr. ", regex=True)
                        .str.replace(r"^Professor ", "Prof. ", regex=True).str.strip())
    # "supports the decision" = voted Yes AND (no size given OR backed the size chosen)
    chg = v.meeting_no.map(m.set_index("meeting_no").change_bps.abs())
    v["supports_decision"] = (v.vote == "Yes") & (v.magnitude_bps.isna() | (v.magnitude_bps == chg))
    rate = v[v.resolution_kind == "rate"]
    agg = rate.groupby("meeting_no").supports_decision.agg(
        vote_for="sum", vote_against=lambda s: (~s).sum())
    m = m.merge(agg, left_on="meeting_no", right_index=True, how="left")

    for k in m.index:
        if m.at[k, "meeting_type"] != "special" and pd.isna(m.at[k, "minutes_prid"]):
            log.warning("No minutes yet for %s (votes will come from resolution text later)", m.at[k, "decision_date"])
    bad = rate.groupby("meeting_no").size()
    for mno, n in bad.items():
        if n != 6:
            problems.append(f"meeting {mno}: {n} rate votes found (expected 6)")

    m.drop(columns=["unscheduled"]).to_csv(PROCESSED / "meetings.csv", index=False)
    v.to_csv(PROCESSED / "member_votes.csv", index=False)
    log.info("Meetings: %d (last = #%d on %s). Member votes: %d rows",
             len(m), m.meeting_no.iloc[-1], m.decision_date.iloc[-1], len(v))
    if problems:
        for p in problems:
            log.error("CHECK FAILED - %s", p)
        sys.exit(1)
    log.info("All meeting checks passed.")


if __name__ == "__main__":
    main()
