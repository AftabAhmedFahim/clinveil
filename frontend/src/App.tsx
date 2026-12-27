import { useEffect, useState } from 'react'
import { fetchHealth } from './api'
import { Badge } from './components/States'
import { OverviewScreen } from './screens/OverviewScreen'
import { QualityScreen } from './screens/QualityScreen'
import { QueryScreen } from './screens/QueryScreen'
import { SafetyScreen } from './screens/SafetyScreen'

type ScreenId = 'overview' | 'query' | 'quality' | 'safety'

const NAV_ITEMS: { id: ScreenId; label: string }[] = [
  { id: 'overview', label: 'Overview' },
  { id: 'query', label: 'Query' },
  { id: 'quality', label: 'Data quality' },
  { id: 'safety', label: 'Safety' },
]

function initialScreen(): ScreenId {
  const path = window.location.pathname.replace(/^\//, '').toLowerCase()
  if (path === 'query' || path === 'quality' || path === 'safety') return path
  return 'overview'
}

function App() {
  const [screen, setScreen] = useState<ScreenId>(initialScreen)
  const [apiOnline, setApiOnline] = useState<boolean | null>(null)

  useEffect(() => {
    let active = true
    fetchHealth()
      .then((res) => {
        if (active) setApiOnline(res.status === 'ok')
      })
      .catch(() => {
        if (active) setApiOnline(false)
      })
    return () => {
      active = false
    }
  }, [])

  const navigate = (next: ScreenId) => {
    setScreen(next)
    const nextPath = next === 'overview' ? '/' : `/${next}`
    window.history.replaceState(null, '', nextPath)
  }

  return (
    <div className="min-h-screen bg-[#f6f8f9] text-slate-900">
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-6 py-3">
          <div className="flex items-center gap-6">
            <button
              type="button"
              onClick={() => navigate('overview')}
              className="flex items-center gap-2.5 text-left"
            >
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-700 text-white shadow-xs">
                <svg
                  className="h-4 w-4"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
                </svg>
              </span>
              <div>
                <div className="text-sm leading-none font-semibold tracking-tight text-slate-900">
                  ClinVeil
                </div>
                <div className="mt-0.5 text-[11px] leading-none text-slate-500">
                  Count-only clinical store
                </div>
              </div>
            </button>

            <nav aria-label="Primary" className="flex items-center gap-1">
              {NAV_ITEMS.map((item) => {
                const active = screen === item.id
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => navigate(item.id)}
                    aria-current={active ? 'page' : undefined}
                    className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                      active
                        ? 'bg-teal-50 text-teal-800'
                        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                    }`}
                  >
                    {item.label}
                  </button>
                )
              })}
            </nav>
          </div>

          <div className="hidden sm:block">
            {apiOnline === null && <Badge tone="slate">Checking API</Badge>}
            {apiOnline === true && <Badge tone="emerald">API online</Badge>}
            {apiOnline === false && <Badge tone="rose">API offline</Badge>}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-7">
        {screen === 'overview' && <OverviewScreen />}
        {screen === 'query' && <QueryScreen />}
        {screen === 'quality' && <QualityScreen />}
        {screen === 'safety' && <SafetyScreen />}
      </main>
    </div>
  )
}

export default App
