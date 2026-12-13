export const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

export function fmtDate(iso, withDay = true) {
  if (!iso) return ''
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  return withDay ? `${d} ${MONTHS[m - 1]} ${y}` : `${MONTHS[m - 1]} ${y}`
}
export const fmtMonth = (iso) => fmtDate(iso, false)
export const pct = (v, dp = 2) => (v == null ? '-' : `${Number(v).toFixed(dp)}%`)
export const signed = (v, dp = 2) => (v == null ? '-' : `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(dp)}`)
export const rupees = (v) =>
  v == null ? '-' : `₹${Math.round(v).toLocaleString('en-IN')}`
export const bps = (v) => (v == null ? '-' : `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v)} bps`)

export function toneWord(t) {
  if (t == null) return 'not scored'
  if (t > 0.25) return 'clearly hawkish'
  if (t > 0.1) return 'hawkish'
  if (t >= -0.1) return 'balanced'
  if (t >= -0.25) return 'dovish'
  return 'clearly dovish'
}
export const toneColor = (t) => (t > 0.1 ? 'var(--color-hawk)' : t < -0.1 ? 'var(--color-dove)' : 'var(--color-ink-3)')

export function decisionText(m) {
  if (!m) return ''
  const by = (Math.abs(m.change_bps) / 100).toFixed(2)
  if (m.decision === 'hike') return `raised the repo rate by ${by}% to ${m.repo_after.toFixed(2)}%`
  if (m.decision === 'cut') return `cut the repo rate by ${by}% to ${m.repo_after.toFixed(2)}%`
  if (m.decision === 'hold') return `kept the repo rate at ${m.repo_after.toFixed(2)}%`
  return 'held a special meeting with no rate decision'
}

export function emi(principal, annualRate, years) {
  const r = annualRate / 1200, n = years * 12
  if (r === 0) return principal / n
  return (principal * r * (1 + r) ** n) / ((1 + r) ** n - 1)
}
// months needed to repay `principal` at `annualRate` with payment `pay`
export function nper(principal, annualRate, pay) {
  const r = annualRate / 1200
  if (pay <= principal * r) return Infinity
  return -Math.log(1 - (principal * r) / pay) / Math.log(1 + r)
}
export function fdInterest(amount, annualRate, years) {
  return amount * (1 + annualRate / 400) ** (years * 4) - amount
}
