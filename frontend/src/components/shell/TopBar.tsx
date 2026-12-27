/**
 * Logo, page tabs, API status and theme switch. Below 1024px the tabs are
 * hidden and the bottom bar takes over navigation.
 * Adapted from Corbel by Code And Chill (MIT)
 * https://21st.dev/@codeandchill/components/corbel-sales-dashboard
 */
import type { Theme } from '../../hooks/useTheme'
import { type Page, PAGES } from '../../navigation'
import { PillTabs } from '../ui/PillTabs'
import { ApiStatus } from './ApiStatus'
import { ThemeSwitch } from './ThemeSwitch'

export function TopBar({
  page,
  onNavigate,
  theme,
  onThemeChange,
}: {
  page: Page
  onNavigate: (page: Page) => void
  theme: Theme
  onThemeChange: (theme: Theme) => void
}) {
  return (
    <header className="z-20 flex items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:sticky lg:top-0 lg:grid lg:grid-cols-[1fr_auto_1fr] lg:bg-[var(--cb-bg)]">
      <button
        type="button"
        onClick={() => onNavigate(PAGES[0])}
        aria-label="ClinVeil: overview"
        className="flex items-center gap-2.5 justify-self-start rounded-[6px]"
      >
        <svg viewBox="0 0 256 256" className="h-[32px] w-[32px] text-[var(--cb-primary)]" fill="currentColor" aria-hidden="true">
          <rect x="72" y="14" width="124" height="36" rx="6" />
          <rect x="34" y="62" width="78" height="36" rx="6" />
          <rect x="156" y="62" width="78" height="36" rx="6" />
          <rect x="22" y="110" width="78" height="36" rx="6" />
          <rect x="34" y="158" width="78" height="36" rx="6" />
          <rect x="156" y="158" width="78" height="36" rx="6" />
          <rect x="72" y="206" width="124" height="36" rx="6" />
        </svg>
        <b className="text-[17px] font-bold tracking-[-0.02em]">ClinVeil</b>
      </button>

      <div className="hidden lg:block">
        <PillTabs
          label="Pages"
          items={PAGES}
          value={page.id}
          onSelect={(id) => onNavigate(PAGES.find((item) => item.id === id)!)}
        />
      </div>

      <div className="flex items-center gap-2.5 justify-self-end">
        <ApiStatus />
        <ThemeSwitch theme={theme} onChange={onThemeChange} />
      </div>
    </header>
  )
}
