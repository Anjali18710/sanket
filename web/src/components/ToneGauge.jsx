// The signature element: a needle on a half-dial from dovish (-0.6) to hawkish (+0.6).
const R = 120, CX = 150, CY = 140, LIM = 0.6

const angle = (t) => Math.PI * (1 - (Math.max(-LIM, Math.min(LIM, t)) + LIM) / (2 * LIM))
const pt = (t, r) => [CX + r * Math.cos(angle(t)), CY - r * Math.sin(angle(t))]

function arc(from, to, r) {
  const [x1, y1] = pt(from, r), [x2, y2] = pt(to, r)
  return `M ${x1} ${y1} A ${r} ${r} 0 0 1 ${x2} ${y2}`
}

export default function ToneGauge({ value, previous, label }) {
  const [nx, ny] = pt(value, R - 18)
  const [px, py] = previous == null ? [0, 0] : pt(previous, R - 4)
  return (
    <svg viewBox="0 0 300 192" className="w-full max-w-[420px]" role="img"
      aria-label={`Tone ${value.toFixed(2)} on a scale from dovish to hawkish${previous != null ? `, previous meeting ${previous.toFixed(2)}` : ''}`}>
      <path d={arc(-LIM, -0.1, R)} stroke="var(--color-dove)" strokeWidth="14" fill="none" />
      <path d={arc(-0.1, 0.1, R)} stroke="var(--color-rule)" strokeWidth="14" fill="none" />
      <path d={arc(0.1, LIM, R)} stroke="var(--color-hawk)" strokeWidth="14" fill="none" />
      {[-0.6, -0.3, 0, 0.3, 0.6].map((t) => {
        const [x1, y1] = pt(t, R + 10), [x2, y2] = pt(t, R + 16)
        return <line key={t} x1={x1} y1={y1} x2={x2} y2={y2} stroke="var(--color-ink-3)" strokeWidth="1.5" />
      })}
      {previous != null && <circle cx={px} cy={py} r="6" fill="var(--color-paper)" stroke="var(--color-ink)" strokeWidth="2" />}
      <line x1={CX} y1={CY} x2={nx} y2={ny} stroke="var(--color-ink)" strokeWidth="4" strokeLinecap="round" />
      <circle cx={CX} cy={CY} r="7" fill="var(--color-ink)" />
      <text x="22" y="165" fontSize="13" fill="var(--color-dove)" fontWeight="600">Dovish</text>
      <text x="278" y="165" fontSize="13" fill="var(--color-hawk)" fontWeight="600" textAnchor="end">Hawkish</text>
      {label && <text x={CX} y="188" fontSize="12" fill="var(--color-ink-2)" textAnchor="middle">{label}</text>}
    </svg>
  )
}
