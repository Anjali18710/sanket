import { useMemo, useState } from 'react'
import { Bar, Cell, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useData } from '../lib/data'
import { Gate } from '../components/Status'
import Section from '../components/Section'
import Term from '../components/Term'
import { decisionText, fmtDate, fmtMonth, toneColor, toneWord } from '../lib/format'

export default function Tone() {
  const t = useData('tone')
  return <Gate states={[t]}>{(tone) => <ToneBody tone={tone} />}</Gate>
}

function ToneBody({ tone }) {
  const rows = tone.timeline.filter((r) => r.tone_score != null)
  const [sel, setSel] = useState(rows[rows.length - 1].meeting_no)
  const m = rows.find((r) => r.meeting_no === sel)
  const tests = tone.tests
  const reg = tests.regression_next_change_bps
  return (
    <>
      <header className="py-10">
        <h1 className="text-[34px] font-semibold md:text-[42px]">Tone decoder</h1>
        <p className="prose-col mt-3 text-lg text-ink-2">
          Every <Term id="mpc">MPC</Term> resolution since October 2016, scored sentence by sentence with a transparent
          word list. Is RBI sounding <Term id="hawkish">hawkish</Term> or <Term id="dovish">dovish</Term>, and does that
          tell us anything about what it does next?
        </p>
      </header>

      <Section title="Every statement, 2016 to today" intro="Select a bar to see that meeting's decision and the words that drove its score.">
        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={rows} margin={{ top: 10, right: 10, bottom: 0, left: -10 }}
              onClick={(e) => e?.activePayload?.[0] && setSel(e.activePayload[0].payload.meeting_no)}>
              <XAxis dataKey="decision_date" tickFormatter={(d) => fmtMonth(d)} tick={{ fontSize: 12 }} minTickGap={40} />
              <YAxis yAxisId="t" domain={[-0.6, 0.6]} tick={{ fontSize: 12 }} />
              <YAxis yAxisId="r" orientation="right" domain={[3, 7]} unit="%" tick={{ fontSize: 12 }} />
              <ReferenceLine yAxisId="t" y={0} stroke="var(--color-ink-3)" />
              <Tooltip labelFormatter={(d) => fmtDate(d)} formatter={(v, n) => (n === 'Repo rate' ? `${v.toFixed(2)}%` : v.toFixed(2))} />
              <Bar yAxisId="t" dataKey="tone_score" name="Tone" cursor="pointer">
                {rows.map((r) => (
                  <Cell key={r.meeting_no} fill={toneColor(r.tone_score)} opacity={r.meeting_no === sel ? 1 : 0.65}
                    stroke={r.meeting_no === sel ? 'var(--color-ink)' : 'none'} strokeWidth={2} />
                ))}
              </Bar>
              <Line yAxisId="r" type="stepAfter" dataKey="repo_after" name="Repo rate" stroke="var(--color-ink)" strokeWidth={2} dot={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <label className="mt-4 flex flex-wrap items-center gap-3 text-sm">
          <span className="text-ink-2">Or pick a meeting:</span>
          <select value={sel} onChange={(e) => setSel(Number(e.target.value))}>
            {rows.map((r) => <option key={r.meeting_no} value={r.meeting_no}>#{r.meeting_no} – {fmtDate(r.decision_date)}</option>)}
          </select>
        </label>
        <div className="mt-6 grid gap-6 border-l-4 pl-5 md:grid-cols-2" style={{ borderColor: toneColor(m.tone_score) }}>
          <div>
            <h3 className="text-xl font-semibold">Meeting #{m.meeting_no}, {fmtDate(m.decision_date)}</h3>
            <p className="mt-2">RBI {decisionText(m)} ({m.vote_against ? `${m.vote_for}–${m.vote_against} vote` : 'unanimous'}).</p>
            <p className="mt-1 text-ink-2">Stance: {m.stance}. Governor {m.governor}.</p>
          </div>
          <div>
            <p><span className="num font-serif text-3xl font-semibold" style={{ color: toneColor(m.tone_score) }}>{m.tone_score >= 0 ? '+' : ''}{m.tone_score.toFixed(2)}</span> <span className="text-ink-2">{toneWord(m.tone_score)}</span></p>
            <p className="mt-1 text-sm text-ink-2">{m.res_hawkish_count} hawkish, {m.res_dovish_count} dovish and {m.res_neutral_count} neutral sentences.
              {m.min_tone_score != null && <> Members' own statements in the minutes: {m.min_tone_score >= 0 ? '+' : ''}{m.min_tone_score.toFixed(2)}.</>}</p>
            <p className="mt-2 text-sm"><span className="font-semibold">Words that drove the score:</span> {m.top_words}</p>
          </div>
        </div>
      </Section>

      <Section title="Does tone predict the next decision?"
        intro={<p>A statement is only useful if it tells you something about what comes next. Here each meeting's tone is matched with the decision at the <em>following</em> meeting.</p>}>
        <NextTable table={tests.next_decision_table} />
        <div className="prose-col mt-6 space-y-3">
          <p>
            Tone and the next rate change move together: a rank correlation of <strong className="num">{tests.spearman_tone_vs_next_change.toFixed(2)}</strong>{' '}
            (1 would be a perfect match, 0 no link).
          </p>
          {reg && (
            <p>
              The tougher test: RBI already announces a <Term id="stance">stance</Term>, and inflation data are public. Does tone add anything beyond those?
              In a simple regression on {reg.n_meetings} meetings, a statement that scores 0.1 more hawkish was followed by a next move about{' '}
              <strong className="num">{reg.coef_tone_bps_per_0_1} <Term id="bps">bps</Term></strong> higher (95% range {reg.coef_tone_95ci_per_0_1[0]} to {reg.coef_tone_95ci_per_0_1[1]} bps),
              even after accounting for stance and the latest CPI. Adding tone lifts the share of next-move variation explained from{' '}
              {Math.round(reg.r2_stance_cpi_only * 100)}% to {Math.round(reg.r2_with_tone * 100)}%.
            </p>
          )}
          <p className="text-ink-2 text-sm">With about 60 meetings this is a pattern, not proof: tone often reacts to the same inflation data that drive the decision.</p>
        </div>
        <h3 className="mt-8 text-xl font-semibold">Before each new rate cycle</h3>
        <table className="data mt-3">
          <thead><tr><th>Cycle</th><th className="r">Tone, meeting before first move</th><th className="r">Average 2–4 meetings earlier</th><th className="r">Shift</th><th>Moved the right way?</th></tr></thead>
          <tbody>
            {tests.turning_points.map((r) => (
              <tr key={r.cycle}><td>{r.cycle}</td><td className="r">{r.tone_meeting_before.toFixed(2)}</td><td className="r">{r.tone_avg_2_to_4_before.toFixed(2)}</td>
                <td className="r">{r.tone_shift >= 0 ? '+' : ''}{r.tone_shift.toFixed(2)}</td>
                <td>{r.shift_in_direction_of_next_cycle ? (Math.abs(r.tone_shift) >= 0.05 ? 'Yes, clearly' : 'Yes, but only slightly') : 'No'}</td></tr>
            ))}
          </tbody>
        </table>
      </Section>

      <Section title="How accurate is the word list?" intro="The scores are only as good as the word list, so it is checked against a sample of independently labelled sentences.">
        <Accuracy acc={tests.accuracy} />
      </Section>

      <Section title="How each member voted" intro={<p>Each row is a member, each square a meeting. A dark square is a <Term id="dissent">dissent</Term>: voting against the decision or for a different size of move.</p>}>
        <VoteGrid votes={tone.votes} members={tone.members} />
        <table className="data mt-8">
          <thead><tr><th>Member</th><th>Served</th><th className="r">Rate votes</th><th className="r">Dissents</th><th className="r">Own statements vs committee tone</th></tr></thead>
          <tbody>
            {tone.members.map((r) => (
              <tr key={r.member_name}>
                <td>{r.member_name}</td><td>{fmtMonth(r.first)} – {fmtMonth(r.last)}</td>
                <td className="r">{r.meetings}</td><td className="r">{r.dissents}</td>
                <td className="r" style={{ color: toneColor(r.tone_vs_committee * 3) }}>{r.tone_vs_committee == null ? '-' : `${r.tone_vs_committee >= 0 ? '+' : ''}${r.tone_vs_committee.toFixed(2)}`}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-2 text-sm text-ink-2">Positive = the member's own statements in the minutes sounded more hawkish than the average member at the same meetings.</p>
      </Section>

      <Section title="The word list" intro={<p>{tone.lexicon_about}</p>}>
        <div className="grid gap-6 md:grid-cols-2">
          <WordGroup title="Hawkish policy phrases" words={tone.lexicon.policy_hawkish} cls="hawk" />
          <WordGroup title="Dovish policy phrases" words={tone.lexicon.policy_dovish} cls="dove" />
          <WordGroup title="Inflation words" words={tone.lexicon.topic_inflation} />
          <WordGroup title="Growth words" words={tone.lexicon.topic_growth} />
          <WordGroup title="Up words" words={tone.lexicon.up} />
          <WordGroup title="Down words" words={tone.lexicon.down} />
        </div>
      </Section>
    </>
  )
}

function NextTable({ table }) {
  const buckets = Object.keys(table)
  const cols = ['cut', 'hold', 'hike']
  return (
    <table className="data max-w-2xl">
      <thead><tr><th>This meeting's tone</th>{cols.map((c) => <th key={c} className="r">Next: {c}</th>)}<th className="r">Hike share</th></tr></thead>
      <tbody>
        {buckets.map((b) => {
          const row = table[b], n = cols.reduce((a, c) => a + (row[c] || 0), 0)
          return (
            <tr key={b}><td>{b}</td>{cols.map((c) => <td key={c} className="r">{row[c] || 0}</td>)}
              <td className="r">{n ? Math.round(((row.hike || 0) / n) * 100) : 0}%</td></tr>
          )
        })}
      </tbody>
    </table>
  )
}

function Accuracy({ acc }) {
  if (!acc || acc.status || acc.accuracy == null) {
    return <p className="prose-col text-ink-2">Labelling of 200 sampled sentences is in progress ({acc?.n_labelled ?? 0} done). The accuracy will appear here once it is complete.</p>
  }
  return (
    <div className="prose-col space-y-3">
      <p>On {acc.n_labelled} randomly sampled sentences ({acc.label_source}{acc.n_changed_in_review != null ? `; ${acc.n_changed_in_review} draft labels changed in review` : ''}), the word list agreed with those labels{' '}
        <strong className="num">{Math.round(acc.accuracy * 100)}%</strong> of the time (Cohen's kappa {acc.kappa_vs_hand.toFixed(2)}, which corrects for chance agreement).</p>
      <p>Most disagreements are misses rather than reversals: the list called {Math.round(acc.missed_as_neutral_rate * 100)}% of sentences neutral when the label had a direction, but got the direction backwards (hawkish for dovish or the reverse) in only {(acc.opposite_direction_rate * 100).toFixed(1)}%. Because each meeting's score averages dozens of sentences, those misses mostly shrink scores towards zero rather than flipping them.</p>
      {!acc.human_reviewed && <p className="text-sm text-hawk">Caution: these reference labels come from an AI assistant and have not yet been checked by a person, so this compares two automatic methods rather than the word list with human judgment.</p>}
      <table className="data">
        <thead><tr><th>Label</th><th className="r">Precision</th><th className="r">Recall</th><th className="r">Hand-labelled</th></tr></thead>
        <tbody>{acc.per_class.map((r) => <tr key={r.label}><td>{r.label}</td><td className="r">{Math.round(r.precision * 100)}%</td><td className="r">{Math.round(r.recall * 100)}%</td><td className="r">{r.n_hand}</td></tr>)}</tbody>
      </table>
      <p className="text-sm text-ink-2">Precision: when the list says “hawkish”, how often a person agrees. Recall: of the sentences a person called hawkish, how many the list caught.</p>
      {acc.inter_rater && <p className="text-sm">Two people labelling the same {acc.inter_rater.n} sentences agreed {Math.round(acc.inter_rater.agreement * 100)}% of the time (kappa {acc.inter_rater.kappa.toFixed(2)}), a ceiling for any automatic method.</p>}
    </div>
  )
}

function VoteGrid({ votes, members }) {
  const meetings = useMemo(() => [...new Map(votes.map((v) => [v.meeting_no, v.decision_date])).entries()].sort((a, b) => a[0] - b[0]), [votes])
  const byKey = useMemo(() => new Map(votes.map((v) => [`${v.member_name}|${v.meeting_no}`, v])), [votes])
  const [hover, setHover] = useState(null)
  return (
    <div>
      <div className="overflow-x-auto">
        <table className="border-separate" style={{ borderSpacing: 2 }}>
          <tbody>
            {members.map((mb) => (
              <tr key={mb.member_name}>
                <th className="sticky left-0 z-10 whitespace-nowrap bg-paper pr-3 text-left text-[13px] font-normal">{mb.member_name.replace(/^(Dr\.|Shri|Prof\.) /, '')}</th>
                {meetings.map(([no, date]) => {
                  const v = byKey.get(`${mb.member_name}|${no}`)
                  const bg = !v ? 'transparent' : v.supports_decision ? 'var(--color-paper-2)' : 'var(--color-ink)'
                  return (
                    <td key={no} className="h-4 w-3 min-w-3 rounded-[2px]" style={{ background: bg, border: v ? '1px solid var(--color-rule)' : 'none' }}
                      onMouseEnter={() => v && setHover({ ...v, date })} onMouseLeave={() => setHover(null)}
                      title={v ? `${mb.member_name}, ${fmtDate(date)}: ${v.supports_decision ? 'with the decision' : 'dissented'}${v.magnitude_bps ? ` (backed ${v.magnitude_bps} bps)` : ''}` : ''} />
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-2 min-h-6 text-sm text-ink-2">
        {hover ? `${hover.member_name}, ${fmtDate(hover.date)}: ${hover.supports_decision ? 'voted with the decision' : 'dissented'}${hover.magnitude_bps ? `, backed a ${hover.magnitude_bps} bps move` : ''}.` : 'Oct 2016 on the left, Dec 2026 on the right. Hover a square for details.'}
      </p>
    </div>
  )
}

function WordGroup({ title, words, cls }) {
  return (
    <div>
      <h3 className="text-base font-semibold">{title}</h3>
      <p className="mt-1 text-sm leading-7">{words.map((w, i) => <span key={w}>{cls ? <mark className={cls}>{w}</mark> : w}{i < words.length - 1 ? ', ' : ''}</span>)}</p>
    </div>
  )
}
