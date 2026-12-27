/**
 * Phone and tablet navigation: the four pages in a bar at the bottom. From
 * 1024px up it is hidden and the tabs in the top bar take over.
 * Adapted from Corbel by Code And Chill (MIT)
 * https://21st.dev/@codeandchill/components/corbel-sales-dashboard
 */
import { type Page, PAGES } from '../../navigation'

export function BottomBar({ page, onNavigate }: { page: Page; onNavigate: (page: Page) => void }) {
  return (
    <nav
      aria-label="Pages"
      className="fixed bottom-3 left-1/2 z-30 flex -translate-x-1/2 gap-1 rounded-full bg-[var(--cb-bar)] p-1.5 text-[var(--cb-on-bar)] shadow-[var(--cb-shadow-pop)] lg:hidden"
    >
      {PAGES.map((item) => (
        <button
          key={item.id}
          type="button"
          onClick={() => onNavigate(item)}
          aria-label={item.label}
          aria-current={item.id === page.id ? 'page' : undefined}
          className="cb-bar-btn"
        >
          <item.icon size={18} aria-hidden="true" />
        </button>
      ))}
    </nav>
  )
}
