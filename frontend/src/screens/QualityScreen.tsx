import { useCallback, useEffect, useState } from 'react'
import { fetchQuality } from '../api'
import { Badge, EmptyState, ErrorState, formatNumber, LoadingState } from '../components/States'
import type { QualityResponse, QualityRule } from '../types'

function kindTone(kind: QualityRule['kind']) {
  if (kind === 'rejected') return 'rose'
  if (kind === 'removed') return 'amber'
  if (kind === 'normalized') return 'teal'
  return 'slate'
}

function kindLabel(kind: QualityRule['kind']) {
  if (kind === 'rejected') return 'Rejected'
  if (kind === 'removed') return 'Removed'
  if (kind === 'normalized') return 'Normalized (kept)'
  return 'Flagged (kept)'
}

export function QualityScreen() {
  const [data, setData] = useState<QualityResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      setData(await fetchQuality())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load data quality report.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  if (loading) return <LoadingState label="Loading data quality report..." />
  if (error) {
    return <ErrorState title="Could not load data quality" message={error} onRetry={load} />
  }
  if (!data || data.files.length === 0) {
    return (
      <EmptyState
        title="No quality metrics found"
        description="Run `python -m clinveil run --data <folder>` to generate per-file validation and normalization counts."
      />
    )
  }

  const balanced = data.files.every((f) => f.read === f.kept + f.rejected + f.removed)

  return (
    <div className="space-y-6">
      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-5 py-3.5">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Row accounting by file</h2>
            <p className="text-xs text-slate-500">Read = kept + rejected + removed</p>
          </div>
          <Badge tone={balanced ? 'emerald' : 'rose'}>
            {balanced ? 'Balanced across all files' : 'Totals mismatch'}
          </Badge>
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
                <th className="px-5 py-2.5 text-right">Kept %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.files.map((file) => {
                const pct = file.read > 0 ? ((file.kept / file.read) * 100).toFixed(2) : '0.00'
                return (
                  <tr key={file.file} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3 font-mono text-xs text-slate-800">{file.file}</td>
                    <td className="px-5 py-3 text-right tabular-nums text-slate-700">
                      {formatNumber(file.read)}
                    </td>
                    <td className="px-5 py-3 text-right tabular-nums font-medium text-teal-800">
                      {formatNumber(file.kept)}
                    </td>
                    <td className="px-5 py-3 text-right tabular-nums text-slate-700">
                      {formatNumber(file.rejected)}
                    </td>
                    <td className="px-5 py-3 text-right tabular-nums text-slate-700">
                      {formatNumber(file.removed)}
                    </td>
                    <td className="px-5 py-3 text-right tabular-nums text-slate-600">{pct}%</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="border-b border-slate-200 px-5 py-3.5">
          <h3 className="text-sm font-semibold text-slate-900">Rows affected by each rule</h3>
          <p className="text-xs text-slate-500">
            These count source rows, not patients, so small numbers are shown. Normalization rules
            are listed even when they changed 0 rows. The rejection log stores no raw row contents
            or original patient IDs.
          </p>
        </div>

        {data.rules.length === 0 ? (
          <div className="p-6">
            <EmptyState
              title="No issues triggered"
              description="Zero rows were rejected, removed, or flagged in this pipeline run."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-medium text-slate-500 uppercase">
                <tr>
                  <th className="px-5 py-2.5">File</th>
                  <th className="px-5 py-2.5">Rule</th>
                  <th className="px-5 py-2.5">Action</th>
                  <th className="px-5 py-2.5">What it did</th>
                  <th className="px-5 py-2.5 text-right">Rows affected</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.rules.map((item) => (
                  <tr key={`${item.file}-${item.rule}`} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3 font-mono text-xs text-slate-800">{item.file}</td>
                    <td className="px-5 py-3 font-mono text-xs text-slate-700">{item.rule}</td>
                    <td className="px-5 py-3">
                      <Badge tone={kindTone(item.kind)}>{kindLabel(item.kind)}</Badge>
                    </td>
                    <td className="px-5 py-3 text-xs text-slate-600">{item.note}</td>
                    <td className="px-5 py-3 text-right tabular-nums font-medium text-slate-900">
                      {formatNumber(item.rows_affected)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
