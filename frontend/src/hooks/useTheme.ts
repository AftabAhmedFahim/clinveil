import { useLayoutEffect, useState } from 'react'

export type Theme = 'light' | 'dark'

const THEME_KEY = 'clinveil-theme'

/** The saved theme. Light if nothing is saved or the browser blocks storage. */
function readSavedTheme(): Theme {
  try {
    return localStorage.getItem(THEME_KEY) === 'dark' ? 'dark' : 'light'
  } catch {
    return 'light'
  }
}

/** Keeps the theme in this browser and writes it to <html>, where index.css reads it. */
export function useTheme() {
  const [theme, setTheme] = useState(readSavedTheme)

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme
    try {
      localStorage.setItem(THEME_KEY, theme)
    } catch {
      // Storage is blocked: the choice still applies until the page is closed.
    }
  }, [theme])

  return { theme, setTheme }
}
