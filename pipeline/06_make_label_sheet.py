r"""
Step 6 - Make the hand-labelling workbook.

Plain words: picks 200 random sentences (100 from resolutions, 100 from members'
statements in the minutes, spread across all years) and puts them in an Excel
file with a dropdown: hawkish / dovish / neutral. Anjali labels them by hand;
these labels become the answer key used to measure the word list's accuracy.

The random seed is fixed (42) so the same 200 sentences are chosen every time.
Output: data/manual/hand_labels.xlsx
"""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from common import MANUAL, PROCESSED, get_logger

log = get_logger("06_make_label_sheet")
SEED = 42

INSTRUCTIONS = [
    ("How to label", ""),
    ("Read each sentence and pick ONE label from the dropdown in column F.", ""),
    ("Ask yourself: 'If I only read this sentence, would it make me expect RBI to RAISE rates / keep them high, "
     "to CUT rates / keep them low, or neither?'", ""),
    ("", ""),
    ("hawkish", "Points toward higher or tighter rates: worry about inflation, inflation risks to the upside, "
                "need to be vigilant, strong growth that could overheat, withdrawing support."),
    ("dovish", "Points toward lower or easier rates: worry about weak growth, inflation falling or below target, "
               "room to support growth, downside risks to growth, need to keep policy accommodative."),
    ("neutral", "Just reports facts or events with no clear policy direction, or is balanced, "
                "or is about something unrelated to the rate decision (e.g. payments systems)."),
    ("", ""),
    ("Tips", ""),
    ("1. Judge the sentence on its own. Do not look up what RBI actually did.", ""),
    ("2. A pure number ('CPI inflation was 5.1 per cent in March') is neutral unless the sentence "
     "says it is worrying or comforting.", ""),
    ("3. If a sentence has both, pick what it mostly emphasises. If it truly balances both, pick neutral.", ""),
    ("4. Do not overthink: about 20-40 seconds per sentence. Use the notes column if unsure.", ""),
    ("", ""),
    ("Examples (written for this guide, not from RBI)", ""),
    ("hawkish", "Price pressures are broadening and could unsettle inflation expectations, warranting vigilance."),
    ("dovish", "With inflation comfortably below target, there is space to support the nascent recovery."),
    ("neutral", "Global trade volumes grew moderately in the second quarter."),
    ("", ""),
    ("Optional: the sheet 'second_labeller' has the first 50 sentences again. If a friend labels those "
     "WITHOUT seeing your answers, we can measure agreement between two people (Cohen's kappa).", ""),
]


def stratified(df, n):
    df = df.copy()
    df["year"] = df.decision_date.str[:4]
    per_year = max(1, n // df.year.nunique())
    picked = df.groupby("year", group_keys=False).apply(
        lambda g: g.sample(min(len(g), per_year), random_state=SEED))
    if len(picked) < n:
        rest = df.drop(picked.index).sample(n - len(picked), random_state=SEED)
        picked = pd.concat([picked, rest])
    return picked.sample(frac=1, random_state=SEED).head(n)


def write_sheet(ws, df, title):
    headers = ["id", "meeting_date", "source", "member", "sentence", "your_label", "notes"]
    ws.append(headers)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F3A5F")
    for r in df.itertuples():
        ws.append([r.sentence_id, r.decision_date, r.doc_type, r.member_name or "", r.text, "", ""])
    widths = {"A": 9, "B": 12, "C": 11, "D": 22, "E": 95, "F": 13, "G": 30}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        row[4].alignment = Alignment(wrap_text=True, vertical="top")
    dv = DataValidation(type="list", formula1='"hawkish,dovish,neutral"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"F2:F{len(df) + 1}")
    ws.freeze_panes = "A2"
    ws.title = title


def main():
    s = pd.read_csv(PROCESSED / "statement_sentences.csv")
    m = pd.read_csv(PROCESSED / "meetings.csv")[["meeting_no", "decision_date"]]
    s = s.merge(m, on="meeting_no")
    s["sentence_id"] = range(1, len(s) + 1)
    s = s[s.text.str.split().str.len().between(8, 70)]
    sample = pd.concat([stratified(s[s.doc_type == "resolution"], 100),
                        stratified(s[s.doc_type == "minutes"], 100)]).sample(frac=1, random_state=SEED)
    sample["member_name"] = sample.member_name.fillna("")
    s[["sentence_id", "meeting_no", "doc_type", "member_name", "sentence_no"]].to_csv(
        PROCESSED / "sentence_ids.csv", index=False)

    out = MANUAL / "hand_labels.xlsx"
    if out.exists():
        log.warning("%s already exists - not overwriting your labels.", out)
        return
    wb = Workbook()
    ins = wb.active
    ins.title = "READ_ME_FIRST"
    for a, b in INSTRUCTIONS:
        ins.append([a, b])
    ins.column_dimensions["A"].width = 60
    ins.column_dimensions["B"].width = 110
    for row in ins.iter_rows():
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
        if row[0].value in ("How to label", "Tips", "hawkish", "dovish", "neutral") or \
                str(row[0].value).startswith("Examples"):
            row[0].font = Font(bold=True)
    write_sheet(wb.create_sheet(), sample, "label_these_200")
    write_sheet(wb.create_sheet(), sample.head(50), "second_labeller")
    wb.save(out)
    log.info("Saved %s with %d sentences", out, len(sample))


if __name__ == "__main__":
    main()
