import { useCallback, useEffect, useState } from 'react'
import { fetchBadInputs } from '../api'
import { Badge, EmptyState, ErrorState, LoadingState } from '../components/States'
import type { BadInputsResponse } from '../types'

export function SafetyScreen() {
  const [data, setData] = useState<BadInputsResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      setData(await fetchBadInputs())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load bad-input safety results.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  if (loading) return <LoadingState label="Loading bad-input safety results..." />
  if (error) {
    return <ErrorState title="Could not load safety report" message={error} onRetry={load} />
  }

  if (!data || data.status === 'not_run' || !data.has_report) {
    return (
      <div className="space-y-6">
        <EmptyState
          title="Bad-input tests have not been run yet"
          description={
            data?.message ??
            'Run `python -m clinveil break --out build` in your terminal to execute the safety scenarios on made-up fixtures.'
          }
          action={
            <div className="flex flex-col items-center gap-3">
              <code className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-800">
                python -m clinveil break --out build
              </code>
              <button
                type="button"
                onClick={load}
                className="rounded-lg border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
              >
                Refresh
              </button>
            </div>
          }
        />
        <DifferencingNote />
      </div>
    )
  }

  if (data.scenarios.length === 0) {
    return (
      <EmptyState
        title="No scenarios in report"
        description="The saved bad-input report contains no scenarios. Re-run `python -m clinveil break --out build`."
      />
    )
  }

  const passedCount = data.scenarios.filter((s) => s.passed).length

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-xs">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">Bad-input safety scenarios</h2>
          <p className="text-xs text-slate-500">
            Executed against made-up fixtures in <code className="text-[11px]">tests/fixtures/bad_inputs/</code>.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Badge tone={data.all_passed ? 'emerald' : 'rose'}>
            {passedCount}/{data.scenarios.length} passed
          </Badge>
          <button
            type="button"
            onClick={load}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
          >
            Refresh
          </button>
        </div>
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-medium text-slate-500 uppercase">
              <tr>
                <th className="px-5 py-2.5">Status</th>
                <th className="px-5 py-2.5">Scenario</th>
                <th className="px-5 py-2.5">Expected</th>
                <th className="px-5 py-2.5">Actual response</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.scenarios.map((scenario) => (
                <tr key={scenario.id} className="hover:bg-slate-50/70">
                  <td className="px-5 py-3.5 align-top whitespace-nowrap">
                    <Badge tone={scenario.passed ? 'emerald' : 'rose'}>
                      {scenario.passed ? 'PASS' : 'FAIL'}
                    </Badge>
                  </td>
                  <td className="px-5 py-3.5 align-top font-medium text-slate-900">
                    {scenario.title}
                  </td>
                  <td className="px-5 py-3.5 align-top text-xs text-slate-600">
                    {scenario.expected}
                  </td>
                  <td className="px-5 py-3.5 align-top font-mono text-xs text-slate-800">
                    {scenario.actual}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <DifferencingNote />
    </div>
  )
}

function DifferencingNote() {
  return (
    <section className="rounded-xl border border-amber-200 bg-amber-50/60 px-5 py-4 text-xs leading-relaxed text-amber-950">
      <span className="font-semibold">Known limitation — differencing risk:</span> The minimum-count
      rule refuses individual queries below 10, but does not prevent subtracting two allowed queries.
      For example, subtracting the research question from the unfiltered T2D + metformin + HbA1c
      &gt; 5.7% count can isolate fewer than 10 patients. See <code>docs/DESIGN.md</code> for
      possible defences.
    </section>
  )
}
