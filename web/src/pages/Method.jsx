import { useData } from '../lib/data'
import Section from '../components/Section'
import Term from '../components/Term'
import { fmtMonth } from '../lib/format'

const SOURCES = [
  ['MPC resolutions and minutes (Oct 2016 onwards)', 'Reserve Bank of India, Monetary Policy Statements', 'https://www.rbi.org.in/Scripts/Annualpolicy.aspx'],
  ['Bank lending and deposit rates, EBLR/MCLR shares, home-loan rates', "RBI, monthly 'Lending and Deposit Rates of Scheduled Commercial Banks'", 'https://www.rbi.org.in/rbi-sourcefiles/lendingrate/LendingRates.aspx'],
  ['Professional forecasts', 'RBI, Survey of Professional Forecasters (bi-monthly)', 'https://www.rbi.org.in/Scripts/BimonthlyPublications.aspx?head=Survey%20of%20Professional%20Forecasters%20-%20Bi-monthly'],
  ['CPI inflation and GDP', 'MOSPI eSankhyiki (public API)', 'https://esankhyiki.mospi.gov.in/'],
]

export default function Method() {
  const { data: meta } = useData('meta')
  return (
    <>
      <header className="py-10">
        <h1 className="text-[34px] font-semibold md:text-[42px]">Method and data</h1>
        <p className="prose-col mt-3 text-lg text-ink-2">
          Everything on this site is produced by a Python and SQL pipeline from free, official sources, and every number can be traced back
          to a document. The pipeline is re-run after each MPC meeting.
        </p>
        <a href="/RBI%20Rate%20Impact%20Model.xlsx" download className="mt-6 inline-block rounded border border-ink bg-ink px-4 py-2 text-sm font-semibold text-paper">
          Download the Excel model
        </a>
        <p className="mt-2 text-sm text-ink-2">Monthly rate data, pass-through by cycle, EMI and FD calculator, what-if grid and forecast scorecard, all with live formulas.</p>
      </header>

      <Section title="Sources">
        <table className="data">
          <thead><tr><th>What</th><th>Source</th></tr></thead>
          <tbody>{SOURCES.map(([w, s, u]) => <tr key={w}><td>{w}</td><td><a className="underline" href={u} target="_blank" rel="noreferrer">{s}</a></td></tr>)}</tbody>
        </table>
        {meta && <p className="mt-3 text-sm text-ink-2">Coverage: {meta.counts.meetings} rate-setting meetings, {meta.counts.sentences.toLocaleString('en-IN')} sentences, {meta.counts.rbi_forecasts} scored RBI forecasts and {meta.counts.spf_forecasts} professional ones. Data through {fmtMonth(meta.data_through.meetings)} (meetings) and {fmtMonth(meta.data_through.bank_rates)} (bank rates).</p>}
      </Section>

      <Section title="How the pipeline works">
        <ol className="prose-col list-decimal space-y-2 pl-5">
          <li>Download every MPC resolution, set of minutes and forecasters' survey from RBI's website, RBI's monthly lending-rate workbook, and CPI and GDP from MOSPI's public API.</li>
          <li>Clean and check: each meeting's repo rate must equal the previous meeting's new rate, the size of each move must match the "by N basis points" wording, the stance must match a hand-coded reference, every vote table must have six members, no months may be missing, and rates must sit between 0% and 20%. If any check fails, nothing is published.</li>
          <li>Load into PostgreSQL. Key results (pass-through, forecast accuracy) are computed both in SQL views and in pandas, and the two must agree.</li>
          <li>Export small data files for this website and rebuild the Excel model.</li>
        </ol>
      </Section>

      <Section title="Tone decoder">
        <div className="prose-col space-y-3">
          <p>Each sentence of the resolution is scored with a published word list. It has two parts: policy phrases that point clearly one way (for example “withdrawal of accommodation” or “support growth”), and topic-and-direction rules, where an inflation word next to an “up” word is hawkish, an inflation word next to a “down” word is dovish, and the same for growth.</p>
          <p>A sentence with more hawkish than dovish points is hawkish, and the reverse is dovish; otherwise it is neutral. The meeting's <Term id="tone">tone score</Term> is (hawkish − dovish) ÷ all sentences. No AI model is involved.</p>
          <p>The word list is checked against 200 randomly sampled sentences whose reference labels were produced by an AI assistant (human review pending; the Tone page shows the current status). Tone is then tested against the <em>next</em> rate decision, including in a regression that already accounts for RBI's stated stance and the latest CPI print.</p>
        </div>
      </Section>

      <Section title="Your wallet">
        <div className="prose-col space-y-3">
          <p>History is split into rate cycles: runs of repo moves in the same direction. For each cycle and each bank rate, <Term id="passthrough">pass-through</Term> = change in the bank rate ÷ change in the repo rate, from the month before the first move to 0, 3, 6 or 12 months after the last move. A window is cut short if the next cycle starts first.</p>
          <p>The calculator uses the lowest, typical (average) and highest 6-month pass-through from cycles since October 2019, when <Term id="eblr">EBLR</Term> loans became mandatory. It applies them to the standard EMI formula and to quarterly-compounded FD interest.</p>
        </div>
      </Section>

      <Section title="Forecast scorecard">
        <div className="prose-col space-y-3">
          <p>RBI's forecasts are extracted from each resolution. Ranges such as 4.5–4.8% are scored at their midpoint, and every extracted number is checked to appear in its source sentence. Statements about past projections are ignored, as are “forecasts” for periods that had already ended.</p>
          <p>Actual quarterly inflation is the average of the three monthly year-on-year rates, which is RBI's own convention. CPI uses the 2012=100 series to December 2025 and 2024=100 after that. GDP growth is computed from constant-price levels, using the base year the forecaster targeted.</p>
          <p>Error = actual − forecast. We report <Term id="bias">bias</Term>, <Term id="mae">mean absolute error</Term> and root-mean-square error, by horizon and period, plus a like-for-like comparison with the <Term id="spf">professional forecasters</Term>' median on the same dates and targets.</p>
        </div>
      </Section>

      <Section title="Limitations">
        <ul className="prose-col list-disc space-y-2 pl-5">
          <li>About 60 meetings and 6 rate cycles is a small sample. Findings are patterns, not proof.</li>
          <li>Tone often follows the latest inflation data rather than leading it. Word lists also miss nuance, sarcasm and some negations.</li>
          <li>Bank rates are averages across banks, not any one bank. Your loan also depends on your bank's spread and reset dates.</li>
          <li>GDP is revised for years, and both CPI and GDP moved to new base years in 2026, so some actuals mix old and new series.</li>
          <li>Monthly rates on new deposits are only published from 2021 (with gaps in 2020), so the FD pass-through rests on fewer cycles.</li>
          <li>The bond-market reaction to each statement is not included yet: free daily 10-year yield data could not be republished. It is the planned next extension.</li>
        </ul>
      </Section>
    </>
  )
}
