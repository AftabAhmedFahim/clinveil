import { Moon, Sun } from 'lucide-react'
import type { Theme } from '../../hooks/useTheme'

/** Switches theme. Phones show only the icon; the full label is always there for screen readers. */
export function ThemeButton({
  theme,
  onChange,
}: {
  theme: Theme
  onChange: (theme: Theme) => void
}) {
  const next: Theme = theme === 'dark' ? 'light' : 'dark'
  const Icon = next === 'dark' ? Moon : Sun

  return (
    <button
      type="button"
      onClick={() => onChange(next)}
      aria-label={`Switch to ${next} theme`}
      title={`Switch to ${next} theme`}
      className="cb-btn max-sm:h-[44px] max-sm:w-[44px] max-sm:flex-none max-sm:p-0"
    >
      <Icon size={17} aria-hidden="true" />
      <span className="max-sm:hidden">{next === 'dark' ? 'Dark theme' : 'Light theme'}</span>
    </button>
  )
}
