import { Database, LayoutGrid, Search, ShieldCheck, type LucideIcon } from 'lucide-react'

export interface Page {
  id: 'overview' | 'query' | 'quality' | 'safety'
  label: string
  path: string
  icon: LucideIcon
}

export const PAGES: Page[] = [
  { id: 'overview', label: 'Overview', path: '/', icon: LayoutGrid },
  { id: 'query', label: 'Query', path: '/query', icon: Search },
  { id: 'quality', label: 'Data quality', path: '/quality', icon: Database },
  { id: 'safety', label: 'Safety', path: '/safety', icon: ShieldCheck },
]

/** Unknown paths, such as the old /settings, open the overview. */
export function pageFromPath(pathname: string): Page {
  const path = pathname.toLowerCase().replace(/\/+$/, '') || '/'
  return PAGES.find((page) => page.path === path) ?? PAGES[0]
}
