import { useCallback, useEffect, useState } from 'react'
import { fetchQuality, fetchResearchQuestion } from '../api'
import { Donut } from '../components/charts/Donut'
import { Gauge } from '../components/charts/Gauge'
import { FileTable } from '../components/FileTable'
import { Badge, type BadgeTone, EmptyState, ErrorState, LoadingState } from '../components/States'
import { Land } from '../components/ui/Land'
import { Panel } from '../components/ui/Panel'
import { formatNumber, formatPercent } from '../format'
import type { DateShiftCheck, QualityResponse, ResearchQuestionResponse } from '../types'

const SHIFT_CHECK: Record<DateShiftCheck['status'], { tone: BadgeTone; label: string; note?: string }> = {
  passed: { tone: 'good', label: 'Passed', note: 'same answer with and without shifting' },
  skipped: { tone: 'warn', label: 'Skipped (--no-shift)' },
  not_run: { tone: 'neutral', label: 'Not run' },
}

interface OverviewData {
  research: ResearchQuestionResponse
  quality: QualityResponse
}

export function OverviewScreen() {
  const [data, setData] = useState<OverviewData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [research, quality] = await Promise.all([fetchResearchQuestion(), fetchQuality()])
      setData({ research, quality })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load overview data.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  if (loading) return <LoadingState label="Loading pipeline overview..." />
  if (error) return <ErrorState title="Could not load overview" message={error} onRetry={load} />
  if (!data || data.quality.files.length === 0) {
    return (
      <EmptyState
        title="No pipeline output yet"
        description={
          <>
            Run <code>python -m clinveil run --data &lt;folder&gt;</code> to build the clean store.
          </>
        }
      />
    )
  }

  const { research, quality } = data
  const sum = (key: 'read' | 'kept' | 'rejected' | 'removed') =>
    quality.files.reduce((total, file) => total + file[key], 0)
  const read = sum('read')
  const kept = sum('kept')
  const rejected = sum('rejected')
  const removed = sum('removed')
  const shift = SHIFT_CHECK[research.date_shift_check.status]

  return (
    <div className="grid grid-cols-12 gap-4">
      {/* The answer has no entrance animation and no count-up: it is readable at once. */}
      <section
        aria-label="Research question"
        className="cb-hero col-span-12 flex flex-wrap items-center justify-between gap-x-10 gap-y-6 p-6 sm:p-8"
      >
        <div className="min-w-0 flex-[1_1_320px]">
          <p className="cb-muted text-[13px] font-semibold">Research question</p>
          <h2 className="mt-2 max-w-3xl text-xl leading-snug font-semibold tracking-[-0.01em] sm:text-2xl">
            {research.question}
          </h2>
          <div className="mt-5 flex flex-wrap items-center gap-2.5">
            <span className="cb-muted text-[13px]">Date shift check</span>
            <Badge tone={shift.tone}>{shift.label}</Badge>
            {shift.note && <span className="cb-muted text-[13px]">{shift.note}</span>}
          </div>
        </div>
        {research.status === 'ok' && research.count !== undefined ? (
          <p className="lg:text-right">
            <b className="block text-[72px] leading-none font-semibold tracking-[-0.04em] sm:text-[96px]">
              {formatNumber(research.count)}
            </b>
            <span className="cb-muted mt-2 block">distinct patients</span>
          </p>
        ) : (
          <div className="max-w-xs">
            <Badge tone="bad">Refused</Badge>
            <p className="mt-2">{research.reason}</p>
          </div>
        )}
      </section>

      <section aria-label="Row totals" className="col-span-12 grid grid-cols-2 gap-4 max-sm:gap-2.5 xl:grid-cols-4">
        <Tile order={0} tone="cb-sky" label="Rows read" value={read} note={`from ${quality.files.length} files`} />
        <Tile order={1} tone="cb-mint" label="Rows kept" value={kept} note={`${formatPercent(kept, read)} of rows read`} />
        <Tile order={2} tone="cb-lemon" label="Rows rejected" value={rejected} note="failed a validation rule" />
        <Tile order={3} tone="cb-coral" label="Rows removed" value={removed} note="exact duplicates" />
      </section>

      <Panel title="Rows kept" order={1} className="col-span-12 lg:col-span-5 xl:col-span-4">
        <Gauge label="of rows kept" part={kept} total={read} />
      </Panel>
      <Panel
        title="Rows read per file"
        description="Slices are true to scale, so a very small file can be hard to see."
        order={2}
        className="col-span-12 lg:col-span-7 xl:col-span-8"
      >
        <Donut
          totalLabel="rows read"
          parts={quality.files.map((file) => ({ label: file.file, value: file.read }))}
        />
      </Panel>

      <Panel title="Row counts by file" order={3} flush className="col-span-12">
        <FileTable files={quality.files} />
      </Panel>

      <p className="cb-muted col-span-12 px-1 text-[13px]">
        <b className="font-semibold text-[var(--cb-text)]">Privacy controls:</b> the column allowlist drops
        names, addresses, SSN, licence, passport, coordinates and encounter IDs. Patient IDs become
        HMAC-SHA256 pseudonyms, counts under 10 are refused, and no endpoint returns patient-level rows.
      </p>
    </div>
  )
}

function Tile({
  order,
  tone,
  label,
  value,
  note,
}: {
  order: number
  tone: 'cb-sky' | 'cb-mint' | 'cb-lemon' | 'cb-coral'
  label: string
  value: number
  note: string
}) {
  return (
    <Land order={order} label={label} className={`cb-tile ${tone} min-w-0 p-5 max-sm:p-4`}>
      <h2 className="cb-muted text-[13px] font-semibold">{label}</h2>
      <p className="mt-2 text-[28px] leading-tight font-semibold tracking-[-0.025em] max-sm:text-[22px]">
        {formatNumber(value)}
      </p>
      <p className="cb-muted mt-1 text-[13px]">{note}</p>
    </Land>
  )
}
