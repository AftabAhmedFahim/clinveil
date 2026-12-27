import { useCallback, useEffect, useState } from 'react'
import { fetchQuality } from '../api'
import { Heatmap } from '../components/charts/Heatmap'
import { FileTable } from '../components/FileTable'
import { Badge, type BadgeTone, EmptyState, ErrorState, LoadingState } from '../components/States'
import { Panel } from '../components/ui/Panel'
import { TableScroll } from '../components/ui/TableScroll'
import { formatNumber } from '../format'
import type { QualityResponse, QualityRule } from '../types'

const KINDS: Record<QualityRule['kind'], { tone: BadgeTone; label: string }> = {
  rejected: { tone: 'bad', label: 'Rejected' },
  removed: { tone: 'warn', label: 'Removed' },
  normalized: { tone: 'good', label: 'Normalized (kept)' },
  flag: { tone: 'neutral', label: 'Flagged (kept)' },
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
        description={
          <>
            Run <code>python -m clinveil run --data &lt;folder&gt;</code> to build the clean store.
          </>
        }
      />
    )
  }

  const balanced = data.files.every((f) => f.read === f.kept + f.rejected + f.removed)

  return (
    <div className="grid gap-4">
      <Panel
        title="Row accounting by file"
        description="Read = kept + rejected + removed"
        action={
          <Badge tone={balanced ? 'good' : 'bad'}>
            {balanced ? 'Balanced across all files' : 'Totals mismatch'}
          </Badge>
        }
        flush
      >
        <FileTable files={data.files} showKeptShare />
      </Panel>

      {data.rules.length === 0 ? (
        <EmptyState
          title="No issues triggered"
          description="Zero rows were rejected, removed, or flagged in this pipeline run."
        />
      ) : (
        <>
          <Panel
            title="Rows affected by rule and file"
            description="Hover, tap, or use the arrow keys for the exact number. Each step on the colour scale means about 100 times more rows."
            order={1}
          >
            <Heatmap files={data.files.map((f) => f.file)} rules={data.rules} />
          </Panel>

          <Panel
            title="What each rule did"
            description="These count source rows, not patients, so small numbers are shown. Normalization rules are listed even when they changed 0 rows. The rejection log stores no raw row contents or original patient IDs."
            order={2}
            flush
          >
            <TableScroll label="What each rule did">
              <table className="cb-table min-w-[760px]">
                <thead>
                  <tr>
                    <th scope="col">File</th>
                    <th scope="col">Rule</th>
                    <th scope="col">Action</th>
                    <th scope="col">What it did</th>
                    <th scope="col" className="num">Rows affected</th>
                  </tr>
                </thead>
                <tbody>
                  {data.rules.map((item) => (
                    <tr key={`${item.file}-${item.rule}`}>
                      <td>{item.file}</td>
                      <th scope="row">
                        <code>{item.rule}</code>
                      </th>
                      <td>
                        <Badge tone={KINDS[item.kind].tone}>{KINDS[item.kind].label}</Badge>
                      </td>
                      <td className="cb-muted">{item.note}</td>
                      <td className="num font-semibold">{formatNumber(item.rows_affected)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableScroll>
          </Panel>
        </>
      )}
    </div>
  )
}
