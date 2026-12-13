import { useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, ReferenceLine, ResponsiveContainer, Scatter, Tooltip, XAxis, YAxis } from 'recharts'
import { useData } from '../lib/data'
import { Gate } from '../components/Status'
import Section from '../components/Section'
import Term from '../components/Term'
import { fmtDate } from '../lib/format'

export default function Forecasts() {
  const f = useData('forecasts')
  return <Gate states={[f]}>{(fc) => <Body fc={fc} />}</Gate>
}

const VARS = { CPI: 'CPI inflation', GDP: 'Real GDP growth' }
const qOrder = (p) => { const [q, fy] = p.split(':'); return Number(fy.slice(0, 4)) * 10 + Number(q[1]) }

function Body({ fc }) {
  const [v, setV] = useState('CPI')
  const s = (src, cut, key, val) => fc.summary.find((r) => r.source === src && r.variable === v && r.cut === cut && (key ? r[key] === val : true))
  const rOv = s('RBI', 'overall'), sOv = s('SPF', 'overall')
  const h2h = fc.head_to_head.filter((r) => r.variable === v)
  const closer = h2h.length ? h2h.filter((r) => r.rbi_closer).length / h2h.length : 0
  const exc = fc.excluding_covid.find((r) => r.variable === v)
  return (
    <>
      <header className="py-10">
        <h1 className="text-[34px] font-semibold md:text-[42px]">Forecast scorecard</h1>
        <p className="prose-col mt-3 text-lg text-ink-2">
          At almost every meeting RBI publishes its own forecasts for <Term id="cpi">inflation</Term> and <Term id="gdp">growth</Term>.
          Here every one of them is checked against what actually happened, and against the median of{' '}
          <Term id="spf">professional forecasters</Term> surveyed at the same time.
        </p>
        <div className="mt-6 flex gap-2" role="tablist">
          {Object.entries(VARS).map(([k, l]) => (
            <button key={k} role="tab" aria-selected={v === k} onClick={() => setV(k)}
              className={`rounded border px-4 py-1.5 text-sm font-semibold ${v === k ? 'border-ink bg-ink text-paper' : 'border-rule bg-white text-ink'}`}>{l}</button>
          ))}
        </div>
      </header>

      <section className="grid gap-0 border-y border-ink/80 md:grid-cols-3 md:divide-x md:divide-rule">
        <Stat label={<>RBI's typical miss (<Term id="mae">MAE</Term>)</>} value={`${rOv.mae.toFixed(2)} pts`} note={`${rOv.n} forecasts. Excluding the COVID years: ${exc.mae.toFixed(2)} pts.`} />
        <Stat label={<>RBI's <Term id="bias">bias</Term></>} value={`${rOv.mean_error >= 0 ? '+' : '−'}${Math.abs(rOv.mean_error).toFixed(2)} pts`} note={Math.abs(rOv.mean_error) < 0.2 ? 'Close to zero: no consistent lean too high or too low over the whole period.' : rOv.mean_error > 0 ? 'Forecasts were too low on average.' : 'Forecasts were too high on average.'} />
        <Stat label="RBI vs professionals" value={`${Math.round(closer * 100)}%`} note={`of ${h2h.length} like-for-like forecasts, RBI was closer. Professionals' MAE overall: ${sOv.mae.toFixed(2)} pts.`} />
      </section>

      <Section title="Forecasts against what happened" intro={<p>Each quarter's actual {v === 'CPI' ? 'CPI inflation' : 'real GDP growth'} (line) with the forecasts RBI made for it at different <Term id="horizon">horizons</Term>. Dots closer to the line are better forecasts.</p>}>
        <PathChart fc={fc} v={v} />
      </Section>

      <Section title="Misses grow the further ahead you look" intro="Average size of a miss by how many quarters ahead the forecast was made.">
        <HorizonChart fc={fc} v={v} />
      </Section>

      <Section title="Before, during and after COVID">
        <table className="data max-w-3xl">
          <thead><tr><th>Target period</th><th className="r">Forecasts</th><th className="r">Bias (actual − forecast)</th><th className="r">MAE</th><th className="r">Within 0.5 pts</th></tr></thead>
          <tbody>
            {['pre-COVID', 'COVID (Apr 2020 - Mar 2022)', 'post-COVID'].map((era) => {
              const r = s('RBI', 'by period', 'era', era)
              return r ? <tr key={era}><td>{era}</td><td className="r">{r.n}</td><td className="r">{r.mean_error >= 0 ? '+' : ''}{r.mean_error.toFixed(2)}</td><td className="r">{r.mae.toFixed(2)}</td><td className="r">{Math.round(r.share_within_0_5pp * 100)}%</td></tr> : null
            })}
          </tbody>
        </table>
      </Section>

      <Section title="The biggest misses" intro={`RBI's ten largest ${v === 'CPI' ? 'inflation' : 'growth'} forecast errors, with what was happening at the time.`}>
        <div className="overflow-x-auto">
          <table className="data min-w-[720px]">
            <thead><tr><th>Made on</th><th>For</th><th className="r">Forecast</th><th className="r">Actual</th><th className="r">Miss</th><th>Context</th></tr></thead>
            <tbody>
              {fc.biggest_misses.filter((r) => r.variable === v).map((r, i) => (
                <tr key={i}><td className="whitespace-nowrap">{fmtDate(r.made_on)}</td><td className="whitespace-nowrap">{r.target_period}</td><td className="r">{r.forecast_value.toFixed(1)}%</td><td className="r">{r.actual_value.toFixed(1)}%</td>
                  <td className="r">{r.error > 0 ? '+' : ''}{r.error.toFixed(1)}</td><td className="text-ink-2">{r.context || ''}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Check any forecast" intro="Pick a meeting to see every forecast RBI made that day, the actual outcome, and the exact sentence it came from.">
        <Lookup fc={fc} />
      </Section>

      <Section title="GDP numbers keep changing" intro={<p>MOSPI revises each year's GDP several times. The table shows how much the level of real GDP changed between the first and the latest estimate (old 2011-12 base). Forecasts here are scored against the latest estimates, and growth actuals use the base year the forecaster was aiming at: 2011-12 for forecasts made before the new 2022-23 series came out on 27 Feb 2026.</p>}>
        <table className="data max-w-3xl">
          <thead><tr><th>Year</th><th>First estimate</th><th>Latest estimate</th><th className="r">Releases</th><th className="r">Level revised by</th></tr></thead>
          <tbody>{fc.gdp_revisions.filter((r) => r.year >= '2016-17').map((r) => <tr key={r.year}><td>{r.year}</td><td>{r.first_release}</td><td>{r.latest_release}</td><td className="r">{r.n_releases}</td><td className="r">{r.level_revision_pct > 0 ? '+' : ''}{r.level_revision_pct.toFixed(2)}%</td></tr>)}</tbody>
        </table>
      </Section>
    </>
  )
}

function Stat({ label, value, note }) {
  return (
    <div className="border-t border-rule py-6 first:border-t-0 md:border-t-0 md:px-6 md:first:pl-0">
      <p className="text-sm font-semibold text-ink-2">{label}</p>
      <p className="num mt-1 font-serif text-4xl font-semibold">{value}</p>
      <p className="mt-1 text-sm text-ink-2">{note}</p>
    </div>
  )
}

function PathChart({ fc, v }) {
  const data = useMemo(() => {
    const m = new Map()
    fc.errors.filter((r) => r.source === 'RBI' && r.variable === v && r.period_kind === 'quarter').forEach((r) => {
      const row = m.get(r.target_period) || { period: r.target_period, actual: r.actual_value, h1: [], h23: [] }
      if (r.horizon_q <= 1) row.h1.push(r.forecast_value)
      else row.h23.push(r.forecast_value)
      m.set(r.target_period, row)
    })
    const avg = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : null)
    return [...m.values()].sort((a, b) => qOrder(a.period) - qOrder(b.period))
      .map((r) => ({ period: r.period, actual: r.actual, near: avg(r.h1), far: avg(r.h23) }))
  }, [fc, v])
  return (
    <div className="h-96">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 10, right: 10, bottom: 0, left: -10 }}>
          <CartesianGrid stroke="var(--color-rule)" vertical={false} />
          <XAxis dataKey="period" tick={{ fontSize: 11 }} minTickGap={24} />
          <YAxis unit="%" tick={{ fontSize: 12 }} domain={v === 'GDP' ? [-25, 25] : [0, 9]} allowDataOverflow />
          <ReferenceLine y={v === 'CPI' ? 4 : 0} stroke="var(--color-ink-3)" strokeDasharray="4 4" />
          <Tooltip formatter={(x) => (x == null ? '-' : `${Number(x).toFixed(2)}%`)} />
          <Legend formatter={(val) => <span style={{ color: 'var(--color-ink)' }}>{val}</span>} />
          <Line dataKey="actual" name="Actual" stroke="var(--color-ink)" strokeWidth={2.5} dot={false} />
          <Scatter dataKey="near" name="RBI forecast, 0-1 quarter ahead" fill="var(--color-gold)" />
          <Scatter dataKey="far" name="RBI forecast, 2-3 quarters ahead" fill="white" stroke="var(--color-gold)" />
        </ComposedChart>
      </ResponsiveContainer>
      {v === 'CPI' && <p className="text-sm text-ink-2">Dashed line: RBI's 4% inflation target.</p>}
    </div>
  )
}

function HorizonChart({ fc, v }) {
  const hs = ['0 (current quarter)', '1 quarter ahead', '2 quarters ahead', '3 quarters ahead']
  const data = hs.map((h) => {
    const r = fc.summary.find((x) => x.source === 'RBI' && x.variable === v && x.cut === 'by horizon' && x.horizon === h)
    const s = fc.summary.find((x) => x.source === 'SPF' && x.variable === v && x.cut === 'by horizon' && x.horizon === h)
    return { h: h.replace(' (current quarter)', ' (this quarter)'), RBI: r?.mae, SPF: s?.mae }
  })
  return (
    <div className="h-72 max-w-3xl">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 10, bottom: 0, left: -10 }}>
          <CartesianGrid stroke="var(--color-rule)" vertical={false} />
          <XAxis dataKey="h" tick={{ fontSize: 12 }} />
          <YAxis tick={{ fontSize: 12 }} unit=" pts" width={70} />
          <Tooltip formatter={(x) => `${Number(x).toFixed(2)} pts`} />
          <Legend />
          <Bar dataKey="RBI" fill="var(--color-gold)" />
          <Bar dataKey="SPF" name="Professional forecasters" fill="var(--color-ink-3)" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

function Lookup({ fc }) {
  const dates = useMemo(() => [...new Set(fc.errors.filter((r) => r.source === 'RBI').map((r) => r.made_on))].sort(), [fc])
  const [d, setD] = useState(dates[dates.length - 1])
  const rows = fc.errors.filter((r) => r.source === 'RBI' && r.made_on === d).sort((a, b) => a.variable.localeCompare(b.variable) || qOrder(a.target_period) - qOrder(b.target_period))
  const sents = [...new Set(fc.sentences.filter((r) => r.made_on === d).map((r) => r.source_sentence))]
  return (
    <div>
      <select value={d} onChange={(e) => setD(e.target.value)} aria-label="Meeting date">
        {dates.map((x) => <option key={x} value={x}>{fmtDate(x)}</option>)}
      </select>
      <table className="data mt-4 max-w-3xl">
        <thead><tr><th>Variable</th><th>For</th><th className="r">Quarters ahead</th><th className="r">Forecast</th><th className="r">Actual</th><th className="r">Miss</th></tr></thead>
        <tbody>{rows.map((r) => <tr key={r.variable + r.target_period}><td>{r.variable}</td><td>{r.target_period}</td><td className="r">{r.horizon_q}</td><td className="r">{r.forecast_value.toFixed(2)}%</td><td className="r">{r.actual_value.toFixed(2)}%</td><td className="r">{r.error > 0 ? '+' : ''}{r.error.toFixed(2)}</td></tr>)}</tbody>
      </table>
      {!rows.length && <p className="mt-2 text-sm text-ink-2">None of this meeting's forecast periods have ended yet.</p>}
      <div className="prose-col mt-4 space-y-2 border-l-2 border-gold pl-4 text-sm text-ink-2">
        {sents.map((t, i) => <p key={i}>“{t}”</p>)}
      </div>
    </div>
  )
}
