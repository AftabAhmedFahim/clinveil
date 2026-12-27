import { Moon, Sun } from 'lucide-react'
import type { Theme } from '../../hooks/useTheme'

/** A switch that is on in the dark theme. The circle's position and slide are in index.css. */
export function ThemeSwitch({
  theme,
  onChange,
}: {
  theme: Theme
  onChange: (theme: Theme) => void
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={theme === 'dark'}
      aria-label="Dark theme"
      onClick={() => onChange(theme === 'dark' ? 'light' : 'dark')}
      className="cb-switch"
    >
      <Moon size={15} aria-hidden="true" />
      <Sun size={15} aria-hidden="true" />
    </button>
  )
}
