r"""
Step 5 - Split MPC documents into sentences.

Plain words: the tone decoder scores one sentence at a time, so we cut every
resolution, and every member's own statement inside the minutes, into
sentences. Paragraph numbers, chart references and very short fragments are
removed.

Output: data/processed/statement_sentences.csv
  meeting_no, doc_type (resolution / minutes), member_name (minutes only),
  sentence_no, text
"""
import re

import pandas as pd

from common import INTERIM, PROCESSED, get_logger

log = get_logger("05_sentences")

ABBR = ["Dr.", "Prof.", "Smt.", "Shri.", "U.S.", "e.g.", "i.e.", "viz.", "Rs.", "No.", "vs.", "St.", "Jan.", "Feb.",
        "Mar.", "Apr.", "Aug.", "Sep.", "Sept.", "Oct.", "Nov.", "Dec.", "p.a.", "Co.", "Ltd.", "Inc."]


def split_sentences(text):
    t = " ".join(text.split())
    for a in ABBR:
        t = t.replace(a, a.replace(".", "<DOT>"))
    t = re.sub(r"(\d)\.(\d)", r"\1<DOT>\2", t)          # decimals 6.25
    t = re.sub(r"\(\s*Chart \d+\s*\)", "", t)            # ( Chart 1 )
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z(‘\"'])", t)
    out = []
    for p in parts:
        p = p.replace("<DOT>", ".").strip()
        p = re.sub(r"^\d{1,3}\.\s+", "", p)              # paragraph numbers "17. "
        p = re.sub(r"^[•\-–]\s*", "", p)
        p = re.sub(r"\s+\d{1,3}\.$", "", p)                # trailing paragraph number "... 42."
        if len(p.split()) >= 6:
            out.append(p)
    return out


def body_of_resolution(text):
    # drop the trailing administrative lines (minutes date, next meeting, signatory)
    cut = re.search(r"The minutes of the MPC.s meeting will be published", text)
    return text[: cut.start()] if cut else text


def member_statements(text):
    """Yield (member, statement text) from minutes."""
    pieces = re.split(r"\n(Statement by (?:Dr\.?|Shri|Prof\.?|Professor|Smt\.?)\s?[^\n]+)\n", text)
    for i in range(1, len(pieces) - 1, 2):
        member = pieces[i].replace("Statement by", "").strip()
        member = re.sub(r"^Dr\.? ?(?=[A-Z])", "Dr. ", member).replace("Professor ", "Prof. ")
        member = re.sub(r"^Prof\.? ", "Prof. ", member)
        yield member, pieces[i + 1]


def main():
    docs = pd.read_csv(INTERIM / "mpc_docs.csv")
    meetings = pd.read_csv(PROCESSED / "meetings.csv")
    rows = []
    res_map = meetings.set_index("resolution_prid").meeting_no.to_dict()
    min_map = meetings.dropna(subset=["minutes_prid"]).set_index("minutes_prid").meeting_no.to_dict()
    for d in docs.itertuples():
        if d.doc_type == "resolution" and d.prid in res_map:
            for k, s in enumerate(split_sentences(body_of_resolution(d.text)), 1):
                rows.append((res_map[d.prid], "resolution", None, k, s))
        elif d.doc_type == "minutes" and float(d.prid) in min_map:
            k = 0
            for member, stmt in member_statements(d.text):
                for s in split_sentences(stmt):
                    k += 1
                    rows.append((min_map[float(d.prid)], "minutes", member, k, s))
    df = pd.DataFrame(rows, columns=["meeting_no", "doc_type", "member_name", "sentence_no", "text"])
    df.to_csv(PROCESSED / "statement_sentences.csv", index=False)
    log.info("Sentences: %d (resolutions %d, minutes %d) from %d meetings",
             len(df), (df.doc_type == "resolution").sum(), (df.doc_type == "minutes").sum(),
             df.meeting_no.nunique())


if __name__ == "__main__":
    main()
