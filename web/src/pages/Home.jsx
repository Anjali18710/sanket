import { Link } from 'react-router-dom'
import { Bar, Cell, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis, ReferenceLine } from 'recharts'
import { useData } from '../lib/data'
import { Gate } from '../components/Status'
import Term from '../components/Term'
import ToneGauge from '../components/ToneGauge'
import Highlight from '../components/Highlight'
import { decisionText, emi, fdInterest, fmtDate, fmtMonth, rupees, toneColor, toneWord } from '../lib/format'

export default function Home() {
  const s = useData('summary')
  const t = useData('tone')
  return (
    <Gate states={[s, t]}>
      {(sum, tone) => <HomeBody sum={sum} tone={tone} />}
    </Gate>
  )
}

function HomeBody({ sum, tone }) {
  const m = sum.latest_meeting
  const prevT = sum.previous_tone
  const w = sum.wallet_example
  const fd = sum.fd_example
  const chg = m.change_bps / 100
  const fdNow = fdInterest(fd.amount, fd.rate_now, fd.years)
  const fdNew = ['low', 'typical', 'high'].map((k) => fdInterest(fd.amount, fd.rate_now + chg * fd.passthrough[k] / 100, fd.years) - fdNow)
  const rbi1 = sum.forecast_headline.find((r) => r.source === 'RBI' && r.variable === 'CPI')
  const spf1 = sum.forecast_headline.find((r) => r.source === 'SPF' && r.variable === 'CPI')
  const recent = tone.timeline.filter((r) => r.tone_score != null && r.decision_date >= '2021-01-01')
  const votesLine = m.vote_against ? `${m.vote_for}–${m.vote_against} vote` : 'unanimous vote'
  const ex = sum.example_sentences.hawkish[0]
  const direction = m.tone_score > prevT ? 'more hawkish than' : 'a little less hawkish than'

  return (
    <>
      <section className="grid items-center gap-8 py-12 md:grid-cols-[1.25fr_1fr]">
        <div>
          <p className="text-ink-2">The latest <Term id="mpc">MPC</Term> decision, {fmtDate(m.decision_date)}</p>
          <h1 className="mt-3 text-[34px] font-semibold leading-[1.15] md:text-[46px]">
            RBI {decisionText(m)}, and its statement read as {toneWord(m.tone_score)}.
          </h1>
          <p className="prose-col mt-5 text-lg text-ink-2">
            <Term id="tone">Tone score</Term> <strong className="num text-ink">{m.tone_score >= 0 ? '+' : ''}{m.tone_score.toFixed(2)}</strong>,{' '}
            {direction} the previous meeting ({prevT >= 0 ? '+' : ''}{prevT.toFixed(2)}). Decided by a {votesLine};{' '}
            <Term id="stance">stance</Term>: {m.stance}. Governor {m.governor}.
          </p>
        </div>
        <div className="flex flex-col items-center">
          <ToneGauge value={m.tone_score} previous={prevT} label="hollow dot = previous meeting" />
        </div>
      </section>

      <blockquote className="prose-col border-l-4 border-hawk pl-5 font-serif text-xl leading-relaxed md:text-2xl">
        “<Highlight text={ex.text} hawk={ex.hawk_hits} />”
        <footer className="mt-2 font-sans text-sm text-ink-2">
          From the {fmtMonth(m.decision_date)} resolution. Highlighted words earned hawkish points.{' '}
          <Link to="/tone" className="underline">See how sentences are scored</Link>
        </footer>
      </blockquote>

      <section className="mt-12 grid gap-0 border-y border-ink/80 md:grid-cols-3 md:divide-x md:divide-rule">
        <div className="py-6 md:pr-6">
          <h2 className="text-lg font-semibold">If you have a home loan</h2>
          <p className="mt-2 text-ink-2">
            On a {rupees(w.loan)} loan over {w.years} years at {w.rate_now.toFixed(2)}%, past cycles suggest this {chg > 0 ? 'hike' : 'move'} adds about
          </p>
          <p className="num mt-2 font-serif text-3xl font-semibold text-hawk">
            {rupees(w.emi_change_low_typical_high[0])} – {rupees(w.emi_change_low_typical_high[2])}
          </p>
          <p className="text-sm text-ink-2">to the monthly EMI (typical {rupees(w.emi_change_low_typical_high[1])}), once banks pass it on. Many banks lengthen the tenure instead.</p>
          <Link to="/wallet" className="mt-3 inline-block text-sm font-semibold underline">Work out your own loan</Link>
        </div>
        <div className="border-t border-rule py-6 md:border-t-0 md:px-6">
          <h2 className="text-lg font-semibold">If you are opening a fixed deposit</h2>
          <p className="mt-2 text-ink-2">
            A new one-year FD of {rupees(fd.amount)} at today's average {fd.rate_now.toFixed(2)}% could earn an extra
          </p>
          <p className="num mt-2 font-serif text-3xl font-semibold text-dove">
            {rupees(fdNew[0])} – {rupees(fdNew[2])}
          </p>
          <p className="text-sm text-ink-2">a year if banks raise new-deposit rates as they did before. Existing FDs keep their old rate.</p>
        </div>
        <div className="border-t border-rule py-6 md:border-t-0 md:pl-6">
          <h2 className="text-lg font-semibold">How far to trust RBI's outlook</h2>
          <p className="mt-2 text-ink-2">Forecasting <Term id="cpi">inflation</Term> one quarter ahead, RBI has missed by</p>
          <p className="num mt-2 font-serif text-3xl font-semibold">{rbi1.mae.toFixed(2)} pts</p>
          <p className="text-sm text-ink-2">on average ({rbi1.n} forecasts), against {spf1.mae.toFixed(2)} pts for professional forecasters.</p>
          <Link to="/forecasts" className="mt-3 inline-block text-sm font-semibold underline">Open the scorecard</Link>
        </div>
      </section>

      <section className="py-12">
        <h2 className="text-2xl font-semibold">Tone and the repo rate since 2021</h2>
        <p className="prose-col mt-2 text-ink-2">
          Bars show each statement's tone (rust = hawkish, teal = dovish); the line is the repo rate. Tone turned hawkish
          in mid-2026, before the first hike in October.
        </p>
        <div className="mt-6 h-72">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={recent} margin={{ top: 10, right: 10, bottom: 0, left: -10 }}>
              <XAxis dataKey="decision_date" tickFormatter={(d) => fmtMonth(d)} tick={{ fontSize: 12 }} minTickGap={30} />
              <YAxis yAxisId="t" domain={[-0.6, 0.6]} tick={{ fontSize: 12 }} />
              <YAxis yAxisId="r" orientation="right" domain={[3, 7]} tick={{ fontSize: 12 }} unit="%" />
              <ReferenceLine yAxisId="t" y={0} stroke="var(--color-ink-3)" />
              <Tooltip formatter={(v, n) => (n === 'Repo rate' ? `${v.toFixed(2)}%` : v.toFixed(2))} labelFormatter={(d) => fmtDate(d)} />
              <Bar yAxisId="t" dataKey="tone_score" name="Tone">
                {recent.map((r) => <Cell key={r.meeting_no} fill={toneColor(r.tone_score)} />)}
              </Bar>
              <Line yAxisId="r" type="stepAfter" dataKey="repo_after" name="Repo rate" stroke="var(--color-ink)" strokeWidth={2} dot={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </section>
    </>
  )
}
