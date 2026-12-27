import type { ReactNode } from 'react'

export function LoadingState({ label }: { label: string }) {
  return (
    <div role="status" className="cb-pane cb-muted flex items-center justify-center gap-3 px-6 py-14">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-[var(--cb-line-2)] border-t-[var(--cb-text)] motion-reduce:animate-none" />
      {label}
    </div>
  )
}

export function ErrorState({
  title,
  message,
  onRetry,
}: {
  title: string
  message: string
  onRetry?: () => void
}) {
  return (
    <div role="alert" className="rounded-[22px] bg-[var(--cb-down-soft)] p-6 text-[var(--cb-down)]">
      <h2 className="text-[15px] font-semibold">{title}</h2>
      <p className="mt-1">{message}</p>
      {onRetry && (
        <button type="button" onClick={onRetry} className="cb-btn mt-4 text-[var(--cb-text)]">
          Try again
        </button>
      )}
    </div>
  )
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string
  description: ReactNode
  action?: ReactNode
}) {
  return (
    <div className="rounded-[22px] border border-dashed border-[var(--cb-line-2)] px-6 py-12 text-center">
      <h2 className="text-[15px] font-semibold">{title}</h2>
      <p className="cb-muted mx-auto mt-1.5 max-w-md">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

const TONE_CLASSES = {
  good: 'bg-[var(--cb-up-soft)] text-[var(--cb-up)]',
  warn: 'bg-[var(--cb-warn-soft)] text-[var(--cb-warn)]',
  bad: 'bg-[var(--cb-down-soft)] text-[var(--cb-down)]',
  neutral: 'cb-well cb-muted',
}

export type BadgeTone = keyof typeof TONE_CLASSES

export function Badge({ tone, children }: { tone: BadgeTone; children: ReactNode }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold whitespace-nowrap ${TONE_CLASSES[tone]}`}
    >
      {children}
    </span>
  )
}
