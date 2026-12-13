import { useMemo, useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useData } from '../lib/data'
import { Gate } from '../components/Status'
import Section from '../components/Section'
import Term from '../components/Term'
import { emi, fdInterest, fmtMonth, nper, rupees } from '../lib/format'

export default function Wallet() {
  const w = useData('wallet')
  const s = useData('summary')
  return <Gate states={[w, s]}>{(wallet, sum) => <WalletBody w={wallet} sum={sum} />}</Gate>
}

const GROUPS = { all_scb: 'All banks', public: 'Public sector banks', private: 'Private banks' }
const SERIES = [
  ['lending_outstanding', 'Loans, outstanding', '#7A4E2D'],
  ['lending_fresh_3m', 'Loans, new (3-month average)', '#A8432A'],
  ['deposit_outstanding', 'Deposits, outstanding', '#246A7A'],
  ['deposit_fresh', 'Deposits, new', '#5FA3B0'],
]

function WalletBody({ w, sum }) {
  return (
    <>
      <header className="py-10">
        <h1 className="text-[34px] font-semibold md:text-[42px]">Your wallet</h1>
        <p className="prose-col mt-3 text-lg text-ink-2">
          When RBI moves the <Term id="repo">repo rate</Term>, how much of it reaches your loan EMI and your fixed deposit, and how fast?
          Measured from RBI's own data on what banks actually charged and paid, month by month.
        </p>
      </header>
      <Calculator w={w} sum={sum} />
      <RatesChart w={w} />
      <TransmissionTable w={w} />
      <Benchmarks w={w} />
    </>
  )
}

function Calculator({ w, sum }) {
  const lr = w.latest_rates
  const [kind, setKind] = useState('home_loan_outstanding')
  const [amount, setAmount] = useState(5000000)
  const [rate, setRate] = useState(lr.home_loan_outstanding)
  const [years, setYears] = useState(20)
  const [repo, setRepo] = useState(sum.latest_meeting.change_bps / 100)
  const [fdAmt, setFdAmt] = useState(500000)
  const [fdRate, setFdRate] = useState(lr.fd_fresh_all)
  const [fdYears, setFdYears] = useState(1)
  const pt = w.calculator[kind]
  const fpt = w.calculator.fd_fresh
  const base = emi(amount, rate, years)
  const res = ['low', 'typical', 'high'].map((k) => {
    const nr = rate + repo * pt[k] / 100
    const e = emi(amount, nr, years)
    const extra = nper(amount, nr, base) - years * 12
    return { k, nr, diff: e - base, extra }
  })
  const fdNow = fdInterest(fdAmt, fdRate, fdYears)
  const fdRes = ['low', 'typical', 'high'].map((k) => fdInterest(fdAmt, fdRate + repo * fpt[k] / 100, fdYears) - fdNow)
  const num = (set) => (e) => set(e.target.value === '' ? 0 : Number(e.target.value))
  const sign = repo > 0 ? '+' : repo < 0 ? '−' : ''

  return (
    <Section title="Calculator" intro={<p>Pick a repo change and your loan. The answer is a range because past rate cycles passed through different amounts ({pt.n_cycles} cycles since {' '}<Term id="eblr">EBLR</Term> loans became the norm in 2019).</p>}>
      <div className="grid gap-10 md:grid-cols-2">
        <div className="space-y-4">
          <label className="block">
            <span className="text-sm font-semibold">Repo rate change: {sign}{Math.abs(repo).toFixed(2)}%</span>
            <input type="range" min="-1" max="1" step="0.25" value={repo} onChange={num(setRepo)} className="mt-2 w-full" aria-label="Repo rate change" />
            <span className="flex justify-between text-xs text-ink-3"><span>−1.00% cut</span><span>+1.00% hike</span></span>
          </label>
          <label className="block"><span className="text-sm font-semibold">Loan type</span>
            <select className="mt-1 block w-full" value={kind} onChange={(e) => { setKind(e.target.value); setRate(e.target.value === 'home_loan_fresh' ? lr.home_loan_fresh : lr.home_loan_outstanding) }}>
              <option value="home_loan_outstanding">Existing home loan (floating rate)</option>
              <option value="home_loan_fresh">New home loan</option>
              <option value="all_loans_outstanding">Any existing bank loan (average)</option>
            </select></label>
          <div className="grid grid-cols-3 gap-3">
            <label className="block text-sm"><span className="font-semibold">Loan (₹)</span><input type="number" min="0" step="100000" value={amount} onChange={num(setAmount)} className="mt-1 w-full" /></label>
            <label className="block text-sm"><span className="font-semibold">Rate (%)</span><input type="number" min="0" step="0.05" value={rate} onChange={num(setRate)} className="mt-1 w-full" /></label>
            <label className="block text-sm"><span className="font-semibold">Years left</span><input type="number" min="1" max="40" value={years} onChange={num(setYears)} className="mt-1 w-full" /></label>
          </div>
          <p className="text-xs text-ink-3">Default rate: average {kind === 'home_loan_fresh' ? 'new' : 'outstanding'} home-loan rate, {fmtMonth(lr.housing_as_of)}.</p>
        </div>
        <div>
          <p className="text-ink-2">Current EMI <strong className="num text-ink">{rupees(base)}</strong> a month. After banks pass on the change, it would move by about</p>
          <p className={`num mt-2 font-serif text-4xl font-semibold ${repo >= 0 ? 'text-hawk' : 'text-dove'}`}>
            {sign}{rupees(Math.abs(res[0].diff))} to {sign}{rupees(Math.abs(res[2].diff))}
          </p>
          <p className="mt-1 text-ink-2">a month; typical {sign}{rupees(Math.abs(res[1].diff))}. New rate {res[0].nr.toFixed(2)}–{res[2].nr.toFixed(2)}%.</p>
          {repo > 0 && Number.isFinite(res[1].extra) && <p className="mt-3 text-sm">If your bank keeps the EMI the same and lengthens the loan instead: about <strong>{Math.round(res[0].extra)}–{Math.round(res[2].extra)} extra months</strong>.</p>}
          {repo < 0 && <p className="mt-3 text-sm">If your bank keeps the EMI and shortens the loan instead, you finish about {Math.round(-res[2].extra)}–{Math.round(-res[0].extra)} months earlier.</p>}
          <p className="mt-3 text-xs text-ink-3">Assumes {Math.round(pt.low)}–{Math.round(pt.high)}% of the repo change reaches the rate within 6 months (typical {Math.round(pt.typical)}%), as in past cycles. Average across banks, not your bank.</p>
        </div>
      </div>

      <div className="mt-10 grid gap-10 border-t border-rule pt-8 md:grid-cols-2">
        <div className="space-y-3">
          <h3 className="text-lg font-semibold">New fixed deposit</h3>
          <div className="grid grid-cols-3 gap-3">
            <label className="block text-sm"><span className="font-semibold">Amount (₹)</span><input type="number" min="0" step="10000" value={fdAmt} onChange={num(setFdAmt)} className="mt-1 w-full" /></label>
            <label className="block text-sm"><span className="font-semibold">Rate (%)</span><input type="number" min="0" step="0.05" value={fdRate} onChange={num(setFdRate)} className="mt-1 w-full" /></label>
            <label className="block text-sm"><span className="font-semibold">Years</span><input type="number" min="1" max="10" value={fdYears} onChange={num(setFdYears)} className="mt-1 w-full" /></label>
          </div>
          <p className="text-xs text-ink-3">Default: average rate on new term deposits, {fmtMonth(lr.as_of)}. Quarterly compounding.</p>
        </div>
        <div>
          <p className="text-ink-2">Interest over the term now: <strong className="num text-ink">{rupees(fdNow)}</strong>. On a new FD opened after banks adjust:</p>
          <p className={`num mt-2 font-serif text-4xl font-semibold ${repo >= 0 ? 'text-dove' : 'text-hawk'}`}>{sign}{rupees(Math.abs(fdRes[0]))} to {sign}{rupees(Math.abs(fdRes[2]))}</p>
          <p className="mt-1 text-sm text-ink-2">Existing FDs keep the rate they were opened at; only new or renewed deposits change.</p>
        </div>
      </div>
    </Section>
  )
}

function RatesChart({ w }) {
  const [group, setGroup] = useState('all_scb')
  const [on, setOn] = useState(Object.fromEntries(SERIES.map(([k]) => [k, true])))
  const data = useMemo(() => w.series.filter((r) => r.month >= '2016-04-01'), [w])
  return (
    <Section title="Repo rate and bank rates, month by month"
      intro={<p>New-loan rates (<Term id="walr">WALR</Term> on fresh loans) jump around as the mix of loans changes each month, so a 3-month average is shown. Outstanding-loan rates move slowly because older loans reset only gradually.</p>}>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
        <select value={group} onChange={(e) => setGroup(e.target.value)} aria-label="Bank group">
          {Object.entries(GROUPS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        {SERIES.map(([k, label, color]) => (
          <label key={k} className="flex items-center gap-1.5">
            <input type="checkbox" checked={on[k]} onChange={() => setOn({ ...on, [k]: !on[k] })} />
            <span className="inline-block h-0.5 w-4" style={{ background: color }} />{label}
          </label>
        ))}
      </div>
      <div className="mt-4 h-96">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 10, right: 10, bottom: 0, left: -10 }}>
            <CartesianGrid stroke="var(--color-rule)" vertical={false} />
            <XAxis dataKey="month" tickFormatter={(d) => fmtMonth(d)} tick={{ fontSize: 12 }} minTickGap={40} />
            <YAxis domain={[2, 12]} ticks={[2, 4, 6, 8, 10, 12]} unit="%" tick={{ fontSize: 12 }} />
            <Tooltip labelFormatter={(d) => fmtMonth(d)} formatter={(v) => (v == null ? '-' : `${Number(v).toFixed(2)}%`)} />
            <Line type="stepAfter" dataKey="repo_rate" name="Repo rate" stroke="var(--color-ink)" strokeWidth={2.5} dot={false} />
            {SERIES.filter(([k]) => on[k]).map(([k, label, color]) => (
              <Line key={k} type="monotone" dataKey={`${k}__${group}`} name={label} stroke={color} strokeWidth={1.8} dot={false} connectNulls={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </Section>
  )
}

function TransmissionTable({ w }) {
  const [h, setH] = useState(6)
  const [group, setGroup] = useState('all_scb')
  const cols = [['lending_fresh', 'New loans'], ['lending_outstanding', 'Existing loans'], ['housing_lending_outstanding', 'Existing home loans'], ['deposit_fresh', 'New FDs'], ['deposit_outstanding', 'Existing FDs']]
  const get = (cycle, rt) => w.transmission.find((r) => r.cycle === cycle && r.rate_type === rt && r.bank_group === (rt.startsWith('housing') ? 'all_scb' : group))
  return (
    <Section title="How much reached bank rates, cycle by cycle"
      intro={<p><Term id="passthrough">Pass-through</Term> = change in the bank rate ÷ change in the repo rate, measured from the month before a cycle's first move to {h} months after its last move. A dash means RBI had not published that series yet, or the window runs into the next cycle.</p>}>
      <div className="flex flex-wrap gap-4 text-sm">
        <label>Months after the last move{' '}
          <select value={h} onChange={(e) => setH(Number(e.target.value))}>{[0, 3, 6, 12].map((x) => <option key={x} value={x}>{x}</option>)}</select></label>
        <label>Banks{' '}
          <select value={group} onChange={(e) => setGroup(e.target.value)}>{Object.entries(GROUPS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      </div>
      <div className="mt-4 overflow-x-auto">
        <table className="data min-w-[720px]">
          <thead><tr><th>Cycle</th><th className="r">Repo change</th>{cols.map(([k, l]) => <th key={k} className="r">{l}</th>)}<th className="r">Months for half to reach new loans</th></tr></thead>
          <tbody>
            {w.cycles.map((c) => (
              <tr key={c.cycle}>
                <td>{c.cycle}{c.first_move >= '2019-10-01' ? '' : <span className="text-ink-3"> (pre-EBLR)</span>}</td>
                <td className="r">{c.total_bps > 0 ? '+' : ''}{(c.total_bps / 100).toFixed(2)}%</td>
                {cols.map(([k]) => { const r = get(c.cycle, k); const v = r?.[`passthrough_pct_${h}m`]; return <td key={k} className="r">{v == null ? '–' : `${Math.round(v)}%`}</td> })}
                <td className="r">{get(c.cycle, 'lending_fresh')?.months_to_half ?? '–'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="prose-col mt-4 text-sm text-ink-2">Values above 100% (2016–17) are not a mistake: after demonetisation in November 2016, banks were flooded with deposits and cut rates by more than RBI did. With so few cycles, read these as patterns rather than precise estimates.</p>
    </Section>
  )
}

function Benchmarks({ w }) {
  const data = useMemo(() => {
    const m = new Map()
    w.benchmark_shares.filter((r) => r.benchmark === 'EBLR').forEach((r) => {
      const row = m.get(r.month) || { month: r.month }
      row[r.bank_group] = r.share_pct
      m.set(r.month, row)
    })
    return [...m.values()].sort((a, b) => a.month.localeCompare(b.month))
  }, [w])
  const last = data[data.length - 1]
  const eblrCycles = w.cycles.filter((c) => c.first_move >= '2019-10-01')
  const pt = (cycle, g) => w.transmission.find((r) => r.cycle === cycle && r.rate_type === 'lending_outstanding' && r.bank_group === g)?.passthrough_pct_6m
  return (
    <Section title="Public and private banks"
      intro={<p>Loans linked to an external benchmark (<Term id="eblr">EBLR</Term>) reset with the repo rate within months; older <Term id="mclr">MCLR</Term> loans lag. Private banks moved their loan books to EBLR much faster than public sector banks. Did that make their existing borrowers' rates move more?</p>}>
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 10, right: 10, bottom: 0, left: -10 }}>
            <CartesianGrid stroke="var(--color-rule)" vertical={false} />
            <XAxis dataKey="month" tickFormatter={(d) => fmtMonth(d)} tick={{ fontSize: 12 }} minTickGap={40} />
            <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 12 }} />
            <Tooltip labelFormatter={(d) => fmtMonth(d)} formatter={(v) => `${Number(v).toFixed(1)}%`} />
            <Legend />
            <Line dataKey="private" name="Private banks" stroke="#A8432A" strokeWidth={2} dot={false} />
            <Line dataKey="all_scb" name="All banks" stroke="var(--color-ink)" strokeWidth={2} dot={false} />
            <Line dataKey="public" name="Public sector banks" stroke="#246A7A" strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-3 text-sm text-ink-2">Share of floating-rate loans linked to an external benchmark. Latest ({fmtMonth(last.month)}): private {last.private?.toFixed(0)}%, public {last.public?.toFixed(0)}%, all banks {last.all_scb?.toFixed(0)}%.</p>
      <table className="data mt-6 max-w-2xl">
        <thead><tr><th>Cycle</th><th className="r">Existing loans, private banks</th><th className="r">Existing loans, public banks</th></tr></thead>
        <tbody>{eblrCycles.map((c) => { const a = pt(c.cycle, 'private'), b = pt(c.cycle, 'public'); return a == null && b == null ? null : <tr key={c.cycle}><td>{c.cycle}</td><td className="r">{a == null ? '–' : `${Math.round(a)}%`}</td><td className="r">{b == null ? '–' : `${Math.round(b)}%`}</td></tr> })}</tbody>
      </table>
      <p className="prose-col mt-3 text-sm text-ink-2">Pass-through 6 months after the last move. The answer is mixed: in the 2025 cuts, private banks' existing-loan rates fell further, but in the 2022–23 hikes both groups moved about the same. A bank's loan mix (for example, more unsecured personal loans that are fixed-rate) matters as well as its benchmark.</p>
    </Section>
  )
}
