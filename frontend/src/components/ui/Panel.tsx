import type { ReactNode } from 'react'
import { Land } from './Land'

/** A bordered card with a heading. `flush` lets a table run to the pane's edges. */
export function Panel({
  title,
  description,
  action,
  order,
  flush = false,
  className = '',
  children,
}: {
  title: string
  description?: ReactNode
  action?: ReactNode
  order?: number
  flush?: boolean
  className?: string
  children: ReactNode
}) {
  return (
    <Land order={order} label={title} className={`cb-pane ${flush ? 'overflow-hidden' : 'p-5'} ${className}`}>
      <header
        className={`flex flex-wrap items-start justify-between gap-x-4 gap-y-2 ${flush ? 'px-5 py-4' : 'mb-5'}`}
      >
        <div className="min-w-0">
          <h2 className="text-[15px] font-semibold">{title}</h2>
          {description && <p className="cb-muted mt-0.5 max-w-3xl text-[13px]">{description}</p>}
        </div>
        {action}
      </header>
      {children}
    </Land>
  )
}
