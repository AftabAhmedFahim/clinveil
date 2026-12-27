import type { ReactNode } from 'react'

/** Lets a wide table scroll sideways inside its pane, by touch or arrow keys, so the page never does. */
export function TableScroll({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="region" aria-label={label} tabIndex={0} className="overflow-x-auto focus-visible:-outline-offset-2">
      {children}
    </div>
  )
}
