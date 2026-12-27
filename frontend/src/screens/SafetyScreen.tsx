import { TriangleAlert } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { fetchBadInputs } from '../api'
import { Badge, EmptyState, ErrorState, LoadingState } from '../components/States'
import { Panel } from '../components/ui/Panel'
import { TableScroll } from '../components/ui/TableScroll'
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
      <div className="grid gap-4">
        <EmptyState
          title="Bad-input tests have not been run yet"
          description="Run this command to test the safety rules on made-up fixtures, then refresh."
          action={
            <div className="flex flex-col items-center gap-4">
              <code className="cb-well rounded-xl px-4 py-2">python -m clinveil break --out build</code>
              <button type="button" onClick={load} className="cb-btn">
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
        description={
          <>
            The saved bad-input report contains no scenarios. Run{' '}
            <code>python -m clinveil break --out build</code> again.
          </>
        }
      />
    )
  }

  const passedCount = data.scenarios.filter((s) => s.passed).length

  return (
    <div className="grid gap-4">
      <Panel
        title="Bad-input scenarios"
        description={
          <>
            Run against made-up fixtures in <code>tests/fixtures/bad_inputs/</code>.
          </>
        }
        action={
          <div className="flex items-center gap-3">
            <Badge tone={data.all_passed ? 'good' : 'bad'}>
              {passedCount}/{data.scenarios.length} passed
            </Badge>
            <button type="button" onClick={load} className="cb-btn">
              Refresh
            </button>
          </div>
        }
        flush
      >
        <TableScroll label="Bad-input scenarios">
          <table className="cb-table min-w-[760px]">
            <thead>
              <tr>
                <th scope="col">Status</th>
                <th scope="col">Scenario</th>
                <th scope="col">Expected</th>
                <th scope="col">Actual response</th>
              </tr>
            </thead>
            <tbody className="align-top">
              {data.scenarios.map((scenario) => (
                <tr key={scenario.id}>
                  <td>
                    <Badge tone={scenario.passed ? 'good' : 'bad'}>{scenario.passed ? 'Pass' : 'Fail'}</Badge>
                  </td>
                  <th scope="row">{scenario.title}</th>
                  <td className="cb-muted">{scenario.expected}</td>
                  <td>{scenario.actual}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableScroll>
      </Panel>

      <DifferencingNote />
    </div>
  )
}

function DifferencingNote() {
  return (
    <section
      aria-label="Known limitation"
      className="flex gap-3.5 rounded-[22px] bg-[var(--cb-warn-soft)] p-5"
    >
      <TriangleAlert size={20} aria-hidden="true" className="mt-0.5 flex-none text-[var(--cb-warn)]" />
      <div>
        <h2 className="text-[15px] font-semibold">Known limitation: differencing</h2>
        <p className="mt-1 max-w-4xl">
          The minimum-count rule refuses any single query below 10, but it does not stop someone
          subtracting two allowed queries. For example, subtracting the research question from the
          unfiltered T2D + metformin + HbA1c &gt; 5.7% count can isolate fewer than 10 patients. See{' '}
          <code>docs/DESIGN.md</code> for possible defences.
        </p>
      </div>
    </section>
  )
}
