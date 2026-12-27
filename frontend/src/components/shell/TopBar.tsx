/**
 * Logo, page tabs, API status and theme button. Below 1024px the tabs are
 * hidden and the bottom bar takes over navigation.
 * Adapted from Corbel by Code And Chill (MIT)
 * https://21st.dev/@codeandchill/components/corbel-sales-dashboard
 */
import type { Theme } from '../../hooks/useTheme'
import { type Page, PAGES } from '../../navigation'
import { PillTabs } from '../ui/PillTabs'
import { ApiStatus } from './ApiStatus'
import { ThemeButton } from './ThemeButton'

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
        className="flex items-center gap-2.5 justify-self-start rounded-[14px] text-left"
      >
        <span className="grid h-10 w-10 flex-none place-items-center rounded-[13px] bg-[var(--cb-pill)] text-[var(--cb-on-pill)]">
          <svg
            viewBox="0 0 24 24"
            className="h-5 w-5"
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
        <span className="leading-tight">
          <b className="block text-[17px] font-bold tracking-[-0.02em]">ClinVeil</b>
          <small className="cb-muted text-xs">Count-only clinical store</small>
        </span>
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
        <ThemeButton theme={theme} onChange={onThemeChange} />
      </div>
    </header>
  )
}
