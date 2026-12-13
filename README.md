# Sanket: reading RBI's monetary policy

Sanket reads every RBI Monetary Policy Committee (MPC) decision since October 2016 and answers three questions:

1. **Tone decoder.** What is RBI signalling (hawkish or dovish), and does the tone predict its next move?
2. **Your wallet.** How much of a repo-rate change reaches loan EMIs and FD rates, and how fast?
3. **Forecast scorecard.** How accurate have RBI's inflation and GDP forecasts been, and are they better than professional forecasters'?

The output is a static website (React) and an auditable Excel model, both produced by a Python + SQL pipeline from free official data. It's refreshed after each MPC meeting.

## Key findings (data through the 4 Dec 2026 meeting)

| Question | Finding |
|---|---|
| Does tone carry information? | Tone vs. next rate change: rank correlation 0.65. After controlling for RBI's stated stance and the latest CPI, a +0.1 more hawkish statement was followed by a next move about 7.5 bps higher (95% CI 4.5 to 10.7 bps). R² rose from 0.24 to 0.41. |
| How accurate is the word list? | Checked against 200 random sentences, with reference labels produced by an AI assistant (not yet reviewed by a person, so this is a weaker check than human labels). The word list rarely reverses the direction (about 3.5% of sentences); most errors call a sentence neutral when it has a lean. Exact accuracy and kappa are in `data/processed/tone_tests.json` and are updated after review. |
| How fast do bank rates follow the repo rate? | In the 2022-23 hiking cycle (+250 bps), 74% reached new-loan rates and 44% reached existing-loan rates within 6 months; new-FD rates moved 92%. Half the move reached new loans in about 4 months, versus about 13 months in the 2019-20 easing cycle (before EBLR became mandatory). |
| Public vs. private banks | Private banks have 91% of floating loans linked to an external benchmark vs. 54% at public banks (Jun 2026). Even so, existing-loan pass-through was similar in 2022-23 (41% vs. 42%) and higher for private banks only in the 2025 cuts (80% vs. 64%). |
| How accurate are RBI's forecasts? | CPI: mean absolute error 0.81 pts over 206 forecasts, with almost no bias (+0.01). The miss grows from 0.32 pts in the current quarter to 1.20 pts three quarters ahead. On 137 like-for-like CPI forecasts, RBI and professional forecasters were statistically tied. GDP misses are dominated by COVID. |

## How it works

```
RBI website ──► download (01-02) ──► parse + validate (03-08) ──┐
MOSPI API   ──► download (09)    ──► actuals (13)              ├─► analysis (10-15) ──► PostgreSQL (16) ──► website JSON + Excel (17-18)
RBI rates   ──► download (09)    ──► bank rates (10)           ─┘
```

| Step | Script | What it does |
|---|---|---|
| 01-02 | `01_discover.py`, `02_download.py` | Find and save 234 MPC pages (resolutions, minutes, Governor's statements) and 66 SPF survey rounds |
| 03-05 | `03_parse_mpc_docs.py`, `04_build_meetings.py`, `05_sentences.py` | Clean text; build the 64-meeting master table and 378 member votes; split into ~17,000 sentences |
| 06 | `06_make_label_sheet.py` | 200-sentence hand-labelling sheet (run once) |
| 07-08 | `07_rbi_forecasts.py`, `08_spf_forecasts.py` | Extract RBI projections from text; read SPF median tables |
| 09-10 | `09_download_actuals.py`, `10_bank_rates.py` | CPI and GDP from MOSPI's API; RBI lending/deposit rate workbook |
| 11 | `11_transmission.py` | Rate cycles and pass-through at 0/3/6/12 months |
| 12, 15 | `12_tone.py`, `15_tone_tests.py` | Word-list tone scores; accuracy vs. hand labels; next-decision tests; members |
| 13-14 | `13_actuals.py`, `14_scorecard.py` | Actual outcomes; forecast errors, bias, MAE, RMSE, RBI vs. SPF |
| 16 | `16_load_db.py` | Load PostgreSQL (Supabase); build SQL views; check SQL and pandas agree |
| 17-18 | `17_export_json.py`, `18_excel.py` | Website data; Excel model with live formulas |

**Data checks (the pipeline stops if any fail):**
- Each meeting's "repo before" equals the previous meeting's "repo after".
- Each move size matches the "by N basis points" wording.
- The parsed stance matches an independent reference list.
- Every vote table has 6 members.
- No missing months.
- Rates are within 0-20%.
- Every extracted forecast number appears in its source sentence.
- SQL views and pandas produce the same pass-through and MAE.

## Run it

```powershell
python -m venv .venv            # use standard Windows Python 3.12
.venv\Scripts\python -m pip install -r requirements.txt
copy config\.env.example config\.env   # then fill in your Supabase details
.venv\Scripts\python pipeline\run_all.py
cd web; npm install; npm run dev       # website on http://localhost:5173
```

## Project structure

```
pipeline/   Python scripts, numbered in run order
sql/        schema.sql (tables) and views.sql (analysis in SQL, window functions)
config/     tone_lexicon.json (the word list), .env (database login, never committed)
data/       raw downloads (not committed), processed CSVs, manual hand labels
excel/      RBI Rate Impact Model.xlsx
web/        React + Vite + Tailwind + Recharts site (deployed on Vercel)
docs/       findings note and interview guide
```

## Data sources

- **RBI:** MPC resolutions and minutes; *Lending and Deposit Rates of Scheduled Commercial Banks* (monthly); Survey of Professional Forecasters.
- **MOSPI** (eSankhyiki public API): CPI-Combined (2012=100 to Dec 2025, 2024=100 from Jan 2026); real GDP (2011-12 and 2022-23 bases).

## Limitations

- ~60 meetings and 6 rate cycles is a small sample, so these are patterns, not proof.
- Word-list scoring misses nuance.
- Bank rates are averages across banks.
- GDP is revised for years, and both CPI and GDP were rebased in 2026.
- Fresh-deposit rates start only in 2021.
- The bond-market reaction test is a planned extension: free daily 10-year G-sec yields couldn't be republished.

*Information only, not financial advice.*
