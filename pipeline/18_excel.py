r"""
Step 18 - Build "RBI Rate Impact Model.xlsx" with real, auditable Excel formulas.

Plain words: the data go in as values (sheet 'Data', 'Forecasts', 'Actuals');
EVERYTHING computed (pass-through, EMI, FD, errors, scorecard) is an Excel
formula, so anyone can click a cell and see how it was calculated.
Blue cells = inputs you can change. Black = formulas.

Notes:
 * Lookups use INDEX/MATCH (works in every Excel version and in Google Sheets;
   XLOOKUP does the same job in Excel 365).
 * "What-if" uses a formula grid instead of Excel's Data Table feature, so it
   also works in Excel for the web.
 * Pivot-style summaries use AVERAGEIFS / COUNTIFS. To add a real PivotTable:
   select the Forecasts table -> Insert -> PivotTable.
Output: excel/RBI Rate Impact Model.xlsx
"""
import json

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from common import ROOT, PROCESSED, get_logger

log = get_logger("18_excel")
OUT = ROOT / "excel" / "RBI Rate Impact Model.xlsx"
F = "Arial"
BLUE = Font(name=F, color="0000FF")
BLACK = Font(name=F, color="000000")
BOLD = Font(name=F, bold=True)
HEAD = Font(name=F, bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="1F3A5F")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
GREEN = Font(name=F, color="008000")
THIN = Border(bottom=Side(style="thin", color="BFBFBF"))
TITLE = Font(name=F, bold=True, size=14)


def header(ws, row, labels, col=1):
    for j, lab in enumerate(labels):
        c = ws.cell(row=row, column=col + j, value=lab)
        c.font, c.fill = HEAD, HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")


def widths(ws, w):
    for k, v in w.items():
        ws.column_dimensions[k].width = v


def fix_chart(ch):
    ch.roundedCorners = False
    if ch.legend is not None:
        ch.legend.overlay = False
    ch.x_axis.delete = False
    ch.y_axis.delete = False


def main():
    br = pd.read_csv(PROCESSED / "bank_rates.csv", parse_dates=["month"])
    repo = pd.read_csv(PROCESSED / "policy_rates.csv", parse_dates=["month"])
    sec = pd.read_csv(PROCESSED / "sector_rates.csv", parse_dates=["month"])
    cyc = pd.read_csv(PROCESSED / "rate_cycles.csv")
    fe = pd.read_csv(PROCESSED / "forecast_errors.csv")
    fc = pd.concat([pd.read_csv(PROCESSED / "forecasts_rbi.csv").assign(source="RBI"),
                    pd.read_csv(PROCESSED / "forecasts_spf.csv").assign(source="SPF")])
    act = pd.read_csv(PROCESSED / "actuals.csv")
    meetings = pd.read_csv(PROCESSED / "meetings.csv")

    wb = Workbook()

    # ------------------------------------------------------------------ README
    ws = wb.active
    ws.title = "README"
    lines = [
        ("RBI Rate Impact Model", TITLE),
        ("Part of the 'Sanket' project: what RBI's repo rate changes mean for loans and deposits, and how accurate RBI's forecasts have been.", None),
        ("", None),
        ("How to use", BOLD),
        ("1. Calculator sheet: change the yellow cells (blue text) - loan amount, tenure, repo change. Everything else updates.", None),
        ("2. Scenarios sheet: EMI change for different loan sizes and repo moves (a formula grid; works in Excel for the web).", None),
        ("3. Transmission sheet: how much of each past repo cycle reached bank rates. Change the horizon (months) in the yellow cell.", None),
        ("4. Forecasts + Scorecard sheets: every RBI and professional (SPF) forecast vs what actually happened.", None),
        ("", None),
        ("Colour code", BOLD),
        ("Blue text on yellow = input you can change. Black text = formula. Green text = link to another sheet. Grey-header tables = source data (values).", None),
        ("", None),
        ("Sources", BOLD),
        ("Bank lending & deposit rates, EBLR shares: RBI, 'Lending and Deposit Rates of Scheduled Commercial Banks' (monthly Excel release).", None),
        ("Repo rate, RBI forecasts: RBI MPC resolutions, Oct 2016 onwards (rbi.org.in).", None),
        ("Professional forecasts: RBI Survey of Professional Forecasters (median).", None),
        ("CPI and GDP actuals: MOSPI (api.mospi.gov.in / eSankhyiki). CPI base 2012=100 to Dec 2025, 2024=100 from Jan 2026; GDP base 2011-12 for forecasts made before 27 Feb 2026, else 2022-23.", None),
        ("", None),
        ("Important", BOLD),
        ("Bank rates are averages across all banks, not any single bank. Pass-through is a historical pattern from only a few rate cycles, so results are shown as a range. Information only - not financial advice.", None),
        (f"Data through: meetings {meetings.decision_date.max()}, bank rates {br.month.max():%b %Y}.", None),
    ]
    for i, (t, f) in enumerate(lines, 1):
        c = ws.cell(row=i, column=1, value=t)
        c.font = f or Font(name=F)
        c.alignment = Alignment(wrap_text=True)
    ws.column_dimensions["A"].width = 130

    # ------------------------------------------------------------------ Data
    d = wb.create_sheet("Data")
    cols = [("Month", None), ("Repo rate (%)", None),
            ("Lending - outstanding, all banks (%)", ("lending_outstanding", "all_scb")),
            ("Lending - outstanding, public banks (%)", ("lending_outstanding", "public")),
            ("Lending - outstanding, private banks (%)", ("lending_outstanding", "private")),
            ("Lending - fresh, all banks (%)", ("lending_fresh", "all_scb")),
            ("Lending - fresh, public banks (%)", ("lending_fresh", "public")),
            ("Lending - fresh, private banks (%)", ("lending_fresh", "private")),
            ("Deposits - outstanding, all banks (%)", ("deposit_outstanding", "all_scb")),
            ("Deposits - outstanding, public banks (%)", ("deposit_outstanding", "public")),
            ("Deposits - outstanding, private banks (%)", ("deposit_outstanding", "private")),
            ("Deposits - fresh, all banks (%)", ("deposit_fresh", "all_scb")),
            ("Home loans - outstanding (%)", ("Housing", "lending_outstanding")),
            ("Home loans - fresh (%)", ("Housing", "lending_fresh"))]
    header(d, 1, [c[0] for c in cols])
    # rows run to the latest repo month; bank-rate cells stay blank where RBI has not published yet
    months = repo[repo.month <= pd.Timestamp(meetings.decision_date.max())].month
    piv = br.pivot_table(index="month", columns=["rate_type", "bank_group"], values="rate")
    hs = sec[sec.sector == "Housing"].pivot_table(index="month", columns="rate_type", values="rate")
    for i, m in enumerate(months, 2):
        d.cell(row=i, column=1, value=m.to_pydatetime()).number_format = "mmm-yyyy"
        d.cell(row=i, column=2, value=float(repo.set_index("month").repo_rate[m]))
        for j, (_, key) in enumerate(cols[2:], 3):
            if key[0] == "Housing":
                v = hs[key[1]].get(m) if key[1] in hs else None
            else:
                v = piv[key].get(m) if key in piv.columns else None
            if v is not None and pd.notna(v):
                d.cell(row=i, column=j, value=round(float(v), 3))
        for j in range(2, len(cols) + 1):
            d.cell(row=i, column=j).number_format = "0.00"
    last_data_row = len(months) + 1
    d.freeze_panes = "B2"
    widths(d, {get_column_letter(j): 14 for j in range(1, len(cols) + 1)})
    d.row_dimensions[1].height = 45
    d.cell(row=last_data_row + 2, column=1,
           value="Source: RBI monthly 'Lending and Deposit Rates of SCBs' workbook; repo = month-end rate from MPC decisions. Blank = not published for that month.").font = Font(name=F, italic=True)

    # ------------------------------------------------------------------ Transmission
    t = wb.create_sheet("Transmission")
    t["A1"], t["A1"].font = "Rate transmission by repo cycle", TITLE
    t["A2"] = "How much of each repo cycle reached bank rates, measured from the month before the first move to N months after the last move (capped at the month before the next cycle starts)."
    t["A2"].font = Font(name=F, italic=True)
    t["A4"], t["A4"].font = "Horizon after last move (months)", BOLD
    t["D4"] = 6
    t["D4"].font, t["D4"].fill = BLUE, INPUT_FILL
    dv = DataValidation(type="list", formula1='"0,3,6,12"', allow_blank=False)
    t.add_data_validation(dv)
    dv.add("D4")
    hdr = ["Cycle", "Type", "First move", "Last move", "Repo change (bps)", "Base month", "Measured month",
           "Data available?"]
    series_cols = list(range(3, len(cols) + 1))  # Data columns C.. (bank series)
    header(t, 6, hdr + [f"{cols[j - 1][0].replace(' (%)', '')}: pass-through %" for j in series_cols])
    t.row_dimensions[6].height = 75
    cyc = cyc.reset_index(drop=True)
    for i, c in cyc.iterrows():
        r = 7 + i
        t.cell(row=r, column=1, value=c.cycle)
        t.cell(row=r, column=2, value=c.type)
        t.cell(row=r, column=3, value=pd.Timestamp(c.first_move).to_pydatetime()).number_format = "dd-mmm-yyyy"
        t.cell(row=r, column=4, value=pd.Timestamp(c.last_move).to_pydatetime()).number_format = "dd-mmm-yyyy"
        t.cell(row=r, column=5, value=int(c.total_bps))
        for k in range(1, 6):
            t.cell(row=r, column=k).font = BLUE
        # base month: first day of the month before the first move
        t.cell(row=r, column=6, value=f"=DATE(YEAR(C{r}),MONTH(C{r})-1,1)").number_format = "mmm-yyyy"
        nxt = f"DATE(YEAR(C{r + 1}),MONTH(C{r + 1})-1,1)" if i < len(cyc) - 1 else "DATE(2999,12,1)"
        t.cell(row=r, column=7, value=f"=DATE(YEAR(D{r}),MONTH(D{r})+$D$4,1)").number_format = "mmm-yyyy"
        t.cell(row=r, column=8, value=f'=IF(AND(G{r}<={nxt},G{r}<=DATE({br.month.max().year},{br.month.max().month},1)),"yes","no - runs into next cycle or beyond data")')
        for k, j in enumerate(series_cols):
            col = get_column_letter(j)
            rng = f"Data!${col}$2:${col}${last_data_row}"
            months_rng = f"Data!$A$2:$A${last_data_row}"
            base = f"INDEX({rng},MATCH(F{r},{months_rng},0))"
            end = f"INDEX({rng},MATCH(G{r},{months_rng},0))"
            cell = t.cell(row=r, column=9 + k,
                          value=f'=IFERROR(IF(OR(H{r}<>"yes",{base}="",{end}=""),"",ROUND(({end}-{base})*100/$E{r}*100,1)),"")')
            cell.number_format = "0.0"
    last_cyc = 6 + len(cyc)
    t.cell(row=last_cyc + 2, column=1, value="Reading: 80 means 80% of the repo move showed up in that bank rate. Blank = rate not published then, or the horizon runs into the next cycle / beyond the data.").font = Font(name=F, italic=True)
    t.cell(row=last_cyc + 3, column=1, value="EBLR era: cycles starting after Oct 2019, when new floating loans had to be linked to an external benchmark (usually the repo rate).").font = Font(name=F, italic=True)
    widths(t, {"A": 30, "B": 11, "C": 13, "D": 13, "E": 11, "F": 11, "G": 11, "H": 13,
               **{get_column_letter(9 + k): 13 for k in range(len(series_cols))}})
    t.freeze_panes = "B7"
    # column letters for later references
    col_of = {cols[j - 1][0]: get_column_letter(9 + k) for k, j in enumerate(series_cols)}
    hl_col = col_of["Home loans - outstanding (%)"]
    fd_col = col_of["Deposits - fresh, all banks (%)"]
    eblr_rows = [7 + i for i, c in cyc.iterrows() if c.first_move >= "2019-10-01"]
    eblr_rng = lambda col: ",".join(f"Transmission!${col}${r}" for r in eblr_rows)

    # ------------------------------------------------------------------ Calculator
    c = wb.create_sheet("Calculator")
    c["A1"], c["A1"].font = "EMI and FD impact calculator", TITLE
    c["A2"] = "Change the yellow cells. Results are a RANGE because past cycles passed through different amounts."
    c["A2"].font = Font(name=F, italic=True)
    rows = [
        ("Inputs", None, None),
        ("Repo rate change (%, e.g. 0.50 or -0.25)", 0.50, "0.00"),
        ("Loan amount (Rs)", 5000000, "#,##0"),
        ("Current loan interest rate (% per year)", None, "0.00"),
        ("Remaining tenure (years)", 20, "0"),
        ("Fixed deposit amount (Rs)", 500000, "#,##0"),
        ("Current FD rate (% per year)", None, "0.00"),
        ("FD tenure (years)", 1, "0"),
    ]
    latest_hl = round(float(hs["lending_outstanding"].dropna().iloc[-1]), 2)
    latest_fd = round(float(piv[("deposit_fresh", "all_scb")].dropna().iloc[-1]), 2)
    r = 3
    for lab, val, fmt in rows:
        c.cell(row=r, column=1, value=lab).font = BOLD if val is None and fmt is None else Font(name=F)
        if fmt:
            v = val if val is not None else (latest_hl if "loan interest" in lab else latest_fd)
            cell = c.cell(row=r, column=2, value=v)
            cell.font, cell.fill, cell.number_format = BLUE, INPUT_FILL, fmt
        r += 1
    c["C6"] = f"Default = average home-loan rate (outstanding), {hs.index.max():%b %Y}"
    c["C9"] = f"Default = average rate on new term deposits, {br.month.max():%b %Y}"
    for k in ("C6", "C9"):
        c[k].font = Font(name=F, italic=True, color="808080")
    # pass-through assumptions linked from Transmission (EBLR-era cycles)
    c["A13"], c["A13"].font = "Pass-through assumptions (from Transmission sheet, EBLR-era cycles)", BOLD
    header(c, 14, ["", "Low", "Typical", "High"])
    c["A15"], c["A16"] = "Home loans (outstanding), %", "New fixed deposits, %"
    for rr, col in ((15, hl_col), (16, fd_col)):
        for cc, fn in ((2, "MIN"), (3, "AVERAGE"), (4, "MAX")):
            cell = c.cell(row=rr, column=cc, value=f"=IFERROR({fn}({eblr_rng(col)}),0)")
            cell.font, cell.number_format = GREEN, "0.0"
    c["A17"] = "Typical = average of the cycles; low/high = smallest and largest seen. Measured at the horizon chosen on the Transmission sheet."
    c["A17"].font = Font(name=F, italic=True)
    # outputs
    c["A19"], c["A19"].font = "Results", BOLD
    header(c, 20, ["", "Low", "Typical", "High"])
    c["A21"] = "Loan rate change (percentage points)"
    c["A22"] = "New loan rate (%)"
    c["A23"] = "Current EMI (Rs/month)"
    c["A24"] = "New EMI if tenure stays the same (Rs/month)"
    c["A25"] = "Change in EMI (Rs/month)"
    c["A26"] = "OR: extra months if EMI stays the same"
    c["A28"] = "FD: interest earned now over tenure (Rs)"
    c["A29"] = "FD: interest on a NEW FD after the repo change (Rs)"
    c["A30"] = "FD: change in interest (Rs)"
    for k, col in enumerate("BCD"):
        pt = f"{col}$15"
        fdpt = f"{col}$16"
        c[f"{col}21"] = f"=$B$4*{pt}/100"
        c[f"{col}22"] = f"=$B$6+{col}21"
        c[f"{col}23"] = "=PMT($B$6/1200,$B$7*12,-$B$5)"
        c[f"{col}24"] = f"=PMT({col}22/1200,$B$7*12,-$B$5)"
        c[f"{col}25"] = f"={col}24-{col}23"
        c[f"{col}26"] = f'=IFERROR(NPER({col}22/1200,-{col}23,$B$5)-$B$7*12,"EMI too small")'
        c[f"{col}28"] = "=FV($B$9/400,$B$10*4,0,-$B$8)-$B$8"
        c[f"{col}29"] = f"=FV(($B$9+$B$4*{fdpt}/100)/400,$B$10*4,0,-$B$8)-$B$8"
        c[f"{col}30"] = f"={col}29-{col}28"
        for rr, fmt in ((21, "0.00"), (22, "0.00"), (23, "#,##0"), (24, "#,##0"), (25, "#,##0;-#,##0;0"),
                        (26, "0.0"), (28, "#,##0"), (29, "#,##0"), (30, "#,##0;-#,##0;0")):
            c[f"{col}{rr}"].number_format = fmt
            c[f"{col}{rr}"].font = BLACK
    c["A32"] = ("Notes: EMI uses PMT (monthly compounding). FD interest uses FV with quarterly compounding, "
                "the common Indian bank convention. Existing FDs do NOT change - only new or renewed FDs get the new rate. "
                "Many banks extend the tenure instead of raising the EMI; row 26 shows that option.")
    c["A32"].font = Font(name=F, italic=True)
    c["A32"].alignment = Alignment(wrap_text=True)
    c.row_dimensions[32].height = 45
    widths(c, {"A": 52, "B": 16, "C": 16, "D": 16})

    # ------------------------------------------------------------------ Scenarios
    s = wb.create_sheet("Scenarios")
    s["A1"], s["A1"].font = "What-if grid: change in monthly EMI (Rs) using TYPICAL pass-through", TITLE
    s["A2"] = "Rows: repo change. Columns: loan amount. Loan rate and tenure come from the Calculator sheet. (A formula grid - same idea as Excel's Data Table.)"
    s["A2"].font = Font(name=F, italic=True)
    loans = [2000000, 3000000, 5000000, 7500000, 10000000]
    moves = [-1.0, -0.75, -0.5, -0.25, 0.25, 0.5, 0.75, 1.0]
    s["A4"] = "Repo change (%) \\ Loan (Rs)"
    s["A4"].font = BOLD
    for j, L in enumerate(loans, 2):
        cell = s.cell(row=4, column=j, value=L)
        cell.font, cell.fill, cell.number_format = BLUE, INPUT_FILL, "#,##0"
    for i, mv in enumerate(moves, 5):
        cell = s.cell(row=i, column=1, value=mv)
        cell.font, cell.fill, cell.number_format = BLUE, INPUT_FILL, "+0.00;-0.00"
        for j in range(2, 2 + len(loans)):
            L = f"{get_column_letter(j)}$4"
            f_ = (f"=PMT((Calculator!$B$6+$A{i}*Calculator!$C$15/100)/1200,Calculator!$B$7*12,-{L})"
                  f"-PMT(Calculator!$B$6/1200,Calculator!$B$7*12,-{L})")
            cc = s.cell(row=i, column=j, value=f_)
            cc.number_format = "+#,##0;-#,##0;0"
    s.conditional_formatting.add(f"B5:{get_column_letter(1 + len(loans))}{4 + len(moves)}",
                                 CellIsRule(operator="greaterThan", formula=["0"], fill=PatternFill("solid", fgColor="F8CBAD")))
    s.conditional_formatting.add(f"B5:{get_column_letter(1 + len(loans))}{4 + len(moves)}",
                                 CellIsRule(operator="lessThan", formula=["0"], fill=PatternFill("solid", fgColor="C6EFCE")))
    widths(s, {"A": 28, **{get_column_letter(j): 14 for j in range(2, 2 + len(loans))}})

    # ------------------------------------------------------------------ Actuals
    a = wb.create_sheet("Actuals")
    header(a, 1, ["Lookup key", "Variable", "Period", "Base / series", "Actual (%)"])
    act = act.copy()
    act["grp"] = act.apply(lambda r: "CPI" if r.variable == "CPI" else r.base, axis=1)
    for i, r in enumerate(act.itertuples(), 2):
        a.cell(row=i, column=1, value=f"=B{i}&\"|\"&C{i}&\"|\"&IF(B{i}=\"CPI\",\"CPI\",D{i})")
        a.cell(row=i, column=2, value=r.variable)
        a.cell(row=i, column=3, value=r.period)
        a.cell(row=i, column=4, value=r.base)
        a.cell(row=i, column=5, value=float(r.actual_value)).number_format = "0.00"
    last_act = len(act) + 1
    a.cell(row=last_act + 2, column=1, value="Source: MOSPI. CPI period value = average of monthly y-o-y inflation; GDP = real growth from constant-price levels (latest estimates).").font = Font(name=F, italic=True)
    widths(a, {"A": 26, "B": 10, "C": 14, "D": 20, "E": 11})
    a.freeze_panes = "A2"

    # ------------------------------------------------------------------ Forecasts
    f = wb.create_sheet("Forecasts")
    header(f, 1, ["Source", "Made on", "Variable", "Target period", "Forecast (%)", "Target ends",
                  "Horizon (quarters)", "GDP base needed", "Actual (%)", "Error = actual - forecast",
                  "Absolute error", "Big miss?"])
    fc = fc.sort_values(["source", "made_on", "variable", "target_period"]).reset_index(drop=True)
    for i, r in enumerate(fc.itertuples(), 2):
        f.cell(row=i, column=1, value=r.source)
        f.cell(row=i, column=2, value=pd.Timestamp(r.made_on).to_pydatetime()).number_format = "dd-mmm-yyyy"
        f.cell(row=i, column=3, value=r.variable)
        f.cell(row=i, column=4, value=r.target_period)
        f.cell(row=i, column=5, value=float(r.forecast_value)).number_format = "0.00"
        # target end date from the period text, e.g. Q3:2026-27 -> 31-Dec-2026
        y = f"VALUE(MID(D{i},4,4))"
        kind = f"LEFT(D{i},2)"
        f.cell(row=i, column=6, value=(
            f'=IF({kind}="Q1",DATE({y},6,30),IF(OR({kind}="Q2",{kind}="H1"),DATE({y},9,30),'
            f'IF({kind}="Q3",DATE({y},12,31),DATE({y}+1,3,31))))')).number_format = "dd-mmm-yyyy"
        f.cell(row=i, column=7, value=(
            f"=(YEAR(F{i})*4+INT((MONTH(F{i})-1)/3))-(YEAR(B{i})*4+INT((MONTH(B{i})-1)/3))"))
        f.cell(row=i, column=8, value=f'=IF(C{i}="CPI","CPI",IF(B{i}<DATE(2026,2,27),"2011-12","2022-23"))')
        key1 = f'C{i}&"|"&D{i}&"|"&H{i}'
        key2 = f'C{i}&"|"&D{i}&"|"&IF(H{i}="2011-12","2022-23","2011-12")'
        lk = lambda k: f"INDEX(Actuals!$E$2:$E${last_act},MATCH({k},Actuals!$A$2:$A${last_act},0))"
        f.cell(row=i, column=9, value=f'=IFERROR({lk(key1)},IFERROR({lk(key2)},""))').number_format = "0.00"
        f.cell(row=i, column=10, value=f'=IF(I{i}="","",ROUND(I{i}-E{i},2))').number_format = "+0.00;-0.00;0.00"
        f.cell(row=i, column=11, value=f'=IF(J{i}="","",ABS(J{i}))').number_format = "0.00"
        f.cell(row=i, column=12, value=f'=IF(K{i}="","",IF(K{i}>IF(C{i}="CPI",1,2),"BIG MISS",""))')
    last_fc = len(fc) + 1
    f.conditional_formatting.add(f"A2:L{last_fc}", FormulaRule(formula=[f'$L2="BIG MISS"'],
                                                             fill=PatternFill("solid", fgColor="F8CBAD")))
    f.cell(row=last_fc + 2, column=1, value="Big miss = off by more than 1 percentage point (CPI) or 2 points (GDP). Rows whose target period has not ended yet have no actual. Forecasts made after the target period ended are excluded from the Scorecard (horizon < 0).").font = Font(name=F, italic=True)
    f.auto_filter.ref = f"A1:L{last_fc}"
    f.freeze_panes = "A2"
    widths(f, {"A": 8, "B": 12, "C": 9, "D": 13, "E": 11, "F": 12, "G": 10, "H": 11, "I": 10, "J": 12, "K": 10, "L": 10})

    # ------------------------------------------------------------------ Scorecard
    sc = wb.create_sheet("Scorecard")
    sc["A1"], sc["A1"].font = "Forecast scorecard (pivot-style, all formulas)", TITLE
    sc["A2"] = "Mean error > 0: forecasts were too LOW on average. MAE = typical size of a miss (percentage points)."
    sc["A2"].font = Font(name=F, italic=True)
    header(sc, 4, ["Source", "Variable", "Horizon (quarters)", "Forecasts scored", "Mean error (bias)",
                   "Mean absolute error", "Share within 0.5 pts"])
    rng = lambda col: f"Forecasts!${col}$2:${col}${last_fc}"
    r = 5
    for src in ("RBI", "SPF"):
        for var in ("CPI", "GDP"):
            for h in ("all", 0, 1, 2, 3):
                sc.cell(row=r, column=1, value=src)
                sc.cell(row=r, column=2, value=var)
                sc.cell(row=r, column=3, value=h)
                hcond = f',{rng("G")},">=0"' if h == "all" else f',{rng("G")},C{r}'
                base = f'{rng("A")},A{r},{rng("C")},B{r}{hcond},{rng("K")},">=0"'
                sc.cell(row=r, column=4, value=f"=COUNTIFS({base})")
                sc.cell(row=r, column=5, value=f'=IFERROR(AVERAGEIFS({rng("J")},{base}),"")').number_format = "+0.00;-0.00;0.00"
                sc.cell(row=r, column=6, value=f'=IFERROR(AVERAGEIFS({rng("K")},{base}),"")').number_format = "0.00"
                sc.cell(row=r, column=7, value=f'=IFERROR(COUNTIFS({base},{rng("K")},"<=0.5")/D{r},"")').number_format = "0%"
                if h == "all":
                    for k in range(1, 8):
                        sc.cell(row=r, column=k).font = BOLD
                r += 1
    last_sc = r - 1
    widths(sc, {"A": 9, "B": 10, "C": 12, "D": 12, "E": 14, "F": 14, "G": 14})
    sc.conditional_formatting.add(f"F5:F{last_sc}", CellIsRule(operator="greaterThan", formula=["1.5"],
                                                              fill=PatternFill("solid", fgColor="F8CBAD")))
    # chart: RBI MAE by horizon
    ch = BarChart()
    ch.type = "col"
    ch.title = "RBI CPI forecasts: typical miss grows with horizon"
    ch.y_axis.title = "Mean absolute error (pp)"
    ch.x_axis.title = "Quarters ahead"
    rbi_cpi_first = 6  # rows 6-9 = RBI CPI horizons 0..3
    ch.add_data(Reference(sc, min_col=6, min_row=rbi_cpi_first, max_row=rbi_cpi_first + 3), titles_from_data=False)
    ch.set_categories(Reference(sc, min_col=3, min_row=rbi_cpi_first, max_row=rbi_cpi_first + 3))
    ch.legend = None
    fix_chart(ch)
    ch.height, ch.width = 7, 14
    sc.add_chart(ch, "I4")

    # ------------------------------------------------------------------ Summary
    su = wb.create_sheet("Summary", 1)
    su["A1"], su["A1"].font = "Summary - key numbers (all linked to the calculation sheets)", TITLE
    items = [
        ("Latest repo rate (%)", f"=INDEX(Data!$B$2:$B${last_data_row},COUNTA(Data!$A$2:$A${last_data_row}))", "0.00"),
        ("Latest average home-loan rate, outstanding (%)", "=Calculator!B6", "0.00"),
        ("Typical share of a repo move reaching home-loan rates (%)", "=Calculator!C15", "0.0"),
        ("Typical share reaching new FD rates (%)", "=Calculator!C16", "0.0"),
        ("EMI change on Rs 50 lakh, 20 yrs, for a +0.50% repo move (Rs/month, typical)", "=Scenarios!D10", "+#,##0;-#,##0"),
        ("RBI CPI forecasts: mean absolute error, all horizons (pp)", "=Scorecard!F5", "0.00"),
        ("Professional forecasters' CPI: mean absolute error (pp)", "=Scorecard!F15", "0.00"),
        ("RBI GDP forecasts: mean absolute error (pp)", "=Scorecard!F10", "0.00"),
    ]
    for i, (lab, frm, fmt) in enumerate(items, 3):
        su.cell(row=i, column=1, value=lab)
        cell = su.cell(row=i, column=2, value=frm)
        cell.number_format, cell.font = fmt, GREEN
    widths(su, {"A": 75, "B": 14})
    # chart: repo vs lending vs deposit
    lc = LineChart()
    lc.title = "Repo rate vs bank lending and deposit rates (all banks)"
    lc.y_axis.title = "% per year"
    first = 2 + int((months < "2016-10-01").sum())
    for colno in (2, 3, 6, 9):
        lc.add_data(Reference(d, min_col=colno, min_row=1, max_row=last_data_row), titles_from_data=True)
    lc.set_categories(Reference(d, min_col=1, min_row=2, max_row=last_data_row))
    lc.x_axis.number_format = "mmm-yy"
    fix_chart(lc)
    lc.height, lc.width = 9, 22
    su.add_chart(lc, "A13")

    wb.calculation.fullCalcOnLoad = True   # Excel recalculates every formula when the file opens
    wb.save(OUT)
    import shutil
    shutil.copy(OUT, ROOT / "web" / "public" / OUT.name)   # downloadable from the website
    log.info("Saved %s", OUT)


if __name__ == "__main__":
    main()
