import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { useData } from '../lib/data'
import { fmtMonth } from '../lib/format'

const LINKS = [
  ['/', 'Latest reading'],
  ['/tone', 'Tone decoder'],
  ['/wallet', 'Your wallet'],
  ['/forecasts', 'Forecast scorecard'],
  ['/method', 'Method & data'],
]

export default function Layout() {
  const { data: meta } = useData('meta')
  const [menu, setMenu] = useState(false)
  const loc = useLocation()
  useEffect(() => { setMenu(false); window.scrollTo(0, 0) }, [loc.pathname])
  return (
    <div className="min-h-screen">
      <header className="border-b border-ink/80">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-4">
          <NavLink to="/" className="flex items-center gap-2">
            <img src="/favicon.svg" alt="" className="h-7 w-7" />
            <span className="font-serif text-xl font-semibold">Sanket</span>
            <span className="hidden text-sm text-ink-2 sm:inline">reading RBI's monetary policy</span>
          </NavLink>
          <button className="md:hidden text-sm font-semibold" onClick={() => setMenu((m) => !m)} aria-expanded={menu}>
            Menu
          </button>
          <nav className="hidden gap-5 md:flex" aria-label="Main">
            {LINKS.map(([to, label]) => (
              <NavLink key={to} to={to} end={to === '/'}
                className={({ isActive }) => `text-[15px] ${isActive ? 'font-semibold text-ink underline decoration-2 underline-offset-8' : 'text-ink-2 hover:text-ink'}`}>
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
        {menu && (
          <nav className="border-t border-rule px-5 py-3 md:hidden" aria-label="Main">
            {LINKS.map(([to, label]) => (
              <NavLink key={to} to={to} end={to === '/'} className="block py-2 text-[15px]">{label}</NavLink>
            ))}
          </nav>
        )}
      </header>
      <main className="mx-auto max-w-6xl px-5">
        <Outlet />
      </main>
      <footer className="mt-16 border-t border-ink/80">
        <div className="mx-auto grid max-w-6xl gap-4 px-5 py-8 text-sm text-ink-2 md:grid-cols-3">
          <p>
            {meta ? <>Last updated after the {fmtMonth(meta.data_through.meetings)} policy. Bank rates to {fmtMonth(meta.data_through.bank_rates)}, CPI to {fmtMonth(meta.data_through.cpi)}.</> : 'Loading…'}
          </p>
          <p>Data: Reserve Bank of India (MPC resolutions and minutes, bank lending and deposit rates, Survey of Professional Forecasters) and MOSPI (CPI, GDP).</p>
          <p>Information only, not financial advice. Bank rates are averages across banks; your bank may differ.</p>
        </div>
      </footer>
    </div>
  )
}
