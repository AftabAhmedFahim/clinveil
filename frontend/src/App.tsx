import { MotionConfig } from 'motion/react'
import { useEffect, useState } from 'react'
import { BottomBar } from './components/shell/BottomBar'
import { TopBar } from './components/shell/TopBar'
import { RiseTitle } from './components/ui/RiseTitle'
import { useTheme } from './hooks/useTheme'
import { type Page, pageFromPath } from './navigation'
import { OverviewScreen } from './screens/OverviewScreen'
import { QualityScreen } from './screens/QualityScreen'
import { QueryScreen } from './screens/QueryScreen'
import { SafetyScreen } from './screens/SafetyScreen'

function App() {
  const [page, setPage] = useState(() => pageFromPath(window.location.pathname))
  const { theme, setTheme } = useTheme()

  // Keeps the address in step with the page, including when an unknown address opened the overview.
  useEffect(() => {
    window.history.replaceState(null, '', page.path)
  }, [page])

  const navigate = (next: Page) => {
    setPage(next)
    window.scrollTo(0, 0)
  }

  return (
    <MotionConfig reducedMotion="user">
      <div className="mx-auto max-w-[1440px]">
        <TopBar page={page} onNavigate={navigate} theme={theme} onThemeChange={setTheme} />
        <main className="px-4 pt-2 pb-28 sm:px-6 lg:pb-10">
          <div className="mb-5">
            <RiseTitle key={page.id} text={page.label} />
          </div>
          {page.id === 'overview' && <OverviewScreen />}
          {page.id === 'query' && <QueryScreen />}
          {page.id === 'quality' && <QualityScreen />}
          {page.id === 'safety' && <SafetyScreen />}
        </main>
      </div>
      <BottomBar page={page} onNavigate={navigate} />
    </MotionConfig>
  )
}

export default App
