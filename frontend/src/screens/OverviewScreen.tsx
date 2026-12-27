import { useCallback, useEffect, useState } from 'react'
import { fetchQuality, fetchResearchQuestion } from '../api'
import { Badge, EmptyState, ErrorState, formatNumber, LoadingState } from '../components/States'
import type { QualityResponse, ResearchQuestionResponse } from '../types'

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
        description="Run `python -m clinveil run --data <folder>` to build the clean store and populate the overview."
      />
    )
  }

  const { research, quality } = data
  const totals = quality.files.reduce(
    (acc, f) => ({
      read: acc.read + f.read,
      kept: acc.kept + f.kept,
      rejected: acc.rejected + f.rejected,
      removed: acc.removed + f.removed,
    }),
    { read: 0, kept: 0, rejected: 0, removed: 0 },
  )

  const shift = research.date_shift_check
  const shiftTone = shift.status === 'passed' ? 'emerald' : shift.status === 'skipped' ? 'amber' : 'slate'
  const shiftLabel =
    shift.status === 'passed'
      ? 'Passed — shifted matches unshifted'
      : shift.status === 'skipped'
        ? 'Skipped (--no-shift)'
        : 'Not run'

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 border-l-4 border-l-teal-700 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-start justify-between gap-6">
          <div className="max-w-2xl">
            <div className="text-xs font-semibold tracking-wider text-teal-700 uppercase">
              Research Question
            </div>
            <h2 className="mt-2 text-lg leading-snug font-medium text-slate-900">
              {research.question}
            </h2>
            <div className="mt-4 flex flex-wrap items-center gap-2.5">
              <span className="text-xs font-medium text-slate-500">Date shift check:</span>
              <Badge tone={shiftTone}>{shiftLabel}</Badge>
            </div>
          </div>

          <div className="min-w-[190px] rounded-lg border border-slate-200 bg-slate-50 px-5 py-4 text-right">
            <div className="text-xs font-medium text-slate-500">Distinct patients</div>
            {research.status === 'ok' && research.count !== undefined ? (
              <div className="mt-1 text-4xl font-semibold tracking-tight text-slate-900 tabular-nums">
                {formatNumber(research.count)}
              </div>
            ) : (
              <div className="mt-2">
                <Badge tone="rose">Refused (&lt; 10)</Badge>
                <p className="mt-1.5 text-xs text-slate-600">{research.reason}</p>
              </div>
            )}
          </div>
        </div>
      </section>

      <section className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Rows read" value={totals.read} accent="slate" />
        <StatCard label="Rows kept" value={totals.kept} accent="teal" />
        <StatCard label="Rejected" value={totals.rejected} accent="rose" />
        <StatCard label="Removed (duplicates)" value={totals.removed} accent="amber" />
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <h3 className="text-sm font-semibold text-slate-900">Pipeline summary by file</h3>
          <span className="text-xs text-slate-500">Aggregate counts only</span>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-medium text-slate-500 uppercase">
              <tr>
                <th className="px-5 py-2.5">File</th>
                <th className="px-5 py-2.5 text-right">Read</th>
                <th className="px-5 py-2.5 text-right">Kept</th>
                <th className="px-5 py-2.5 text-right">Rejected</th>
                <th className="px-5 py-2.5 text-right">Removed</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {quality.files.map((file) => (
                <tr key={file.file} className="hover:bg-slate-50/70">
                  <td className="px-5 py-2.5 font-mono text-xs text-slate-800">{file.file}</td>
                  <td className="px-5 py-2.5 text-right tabular-nums text-slate-700">
                    {formatNumber(file.read)}
                  </td>
                  <td className="px-5 py-2.5 text-right tabular-nums font-medium text-teal-800">
                    {formatNumber(file.kept)}
                  </td>
                  <td className="px-5 py-2.5 text-right tabular-nums text-slate-700">
                    {formatNumber(file.rejected)}
                  </td>
                  <td className="px-5 py-2.5 text-right tabular-nums text-slate-700">
                    {formatNumber(file.removed)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white px-5 py-4 text-xs text-slate-600">
        <span className="font-semibold text-slate-800">Privacy controls active:</span> Column
        allowlist drops names, addresses, SSN, licence, passport, coordinates, and encounter IDs.
        Patient IDs use HMAC-SHA256 pseudonyms, counts under 10 are suppressed, and no endpoint
        returns patient-level rows.
      </section>
    </div>
  )
}

function StatCard({
  label,
  value,
  accent,
}: {
  label: string
  value: number
  accent: 'slate' | 'teal' | 'rose' | 'amber'
}) {
  const valueClass =
    accent === 'teal'
      ? 'text-teal-800'
      : accent === 'rose' && value > 0
        ? 'text-rose-700'
        : accent === 'amber' && value > 0
          ? 'text-amber-700'
          : 'text-slate-900'

  return (
    <div className="rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-xs">
      <div className="text-xs font-medium text-slate-500">{label}</div>
      <div className={`mt-1.5 text-2xl font-semibold tracking-tight tabular-nums ${valueClass}`}>
        {formatNumber(value)}
      </div>
    </div>
  )
}
