/**
 * Rows affected per rule and file. One tab stop: arrow keys move between cells.
 * The exact value shows on hover and on keyboard focus.
 *
 * Corbel's colour scale is linear. Our counts run from 0 to over a million, so
 * this scale is logarithmic: each colour step means about 100 times more rows.
 * "0 rows" shows a 0, and "not reported" shows a dash on a hatched cell, so the
 * two differ by more than colour.
 *
 * Adapted from Corbel by Code And Chill (MIT)
 * https://21st.dev/@codeandchill/components/corbel-sales-dashboard
 */
import { type KeyboardEvent, useRef, useState } from 'react'
import { formatNumber } from '../../format'
import type { QualityRule } from '../../types'

const BANDS = [
  { label: '0', colour: 'var(--cb-heat-0)' },
  { label: '1–99', colour: 'var(--cb-heat-1)' },
  { label: '100–9,999', colour: 'var(--cb-heat-2)' },
  { label: '10,000–999,999', colour: 'var(--cb-heat-3)' },
  { label: '1,000,000+', colour: 'var(--cb-heat-4)' },
]

/** Index into BANDS: 0 rows is band 0, then one band per factor of 100 (2 on a log10 scale). */
function bandOf(rows: number): number {
  if (rows === 0) return 0
  return Math.min(BANDS.length - 1, Math.floor(Math.log10(rows) / 2) + 1)
}

const REPORTED = 'border border-[var(--cb-line-2)]'
const NOT_REPORTED = 'cb-hatch border border-dashed border-[var(--cb-line-2)]'

interface ActiveCell {
  row: number
  col: number
  x: number
  y: number
}

export function Heatmap({ files, rules }: { files: string[]; rules: QualityRule[] }) {
  const wrapper = useRef<HTMLDivElement>(null)
  const [active, setActive] = useState<ActiveCell | null>(null)
  const [tabStop, setTabStop] = useState({ row: 0, col: 0 })

  const ruleNames = [...new Set(rules.map((item) => item.rule))].sort()
  const rowsFor = (rule: string, file: string) =>
    rules.find((item) => item.rule === rule && item.file === file)?.rows_affected
  const describe = (rows: number | undefined) =>
    rows === undefined ? 'Not reported' : `${formatNumber(rows)} ${rows === 1 ? 'row' : 'rows'}`

  const show = (row: number, col: number, cell: HTMLElement) => {
    const box = wrapper.current!.getBoundingClientRect()
    const target = cell.getBoundingClientRect()
    const centre = target.left - box.left + target.width / 2
    // Keep the 190px wide tooltip inside the pane.
    const x = Math.min(Math.max(centre, 95), box.width - 95)
    setActive({ row, col, x, y: target.top - box.top })
  }

  const handleKeyDown = (event: KeyboardEvent, row: number, col: number) => {
    const moves: Record<string, [number, number]> = {
      ArrowUp: [row - 1, col],
      ArrowDown: [row + 1, col],
      ArrowLeft: [row, col - 1],
      ArrowRight: [row, col + 1],
      Home: [row, 0],
      End: [row, files.length - 1],
    }
    if (event.key === 'Escape') setActive(null)
    const move = moves[event.key]
    if (!move) return
    event.preventDefault()
    wrapper.current?.querySelector<HTMLElement>(`[data-cell="${move[0]}-${move[1]}"]`)?.focus()
  }

  return (
    <div>
      <div ref={wrapper} className="relative">
        <table
          role="grid"
          aria-label="Rows affected by rule and file"
          className="w-full table-fixed border-separate border-spacing-1"
          onPointerLeave={() => setActive(null)}
        >
          <thead>
            <tr className="cb-muted text-[11px] sm:text-xs">
              <th scope="col" className="w-[122px] text-left font-semibold sm:w-[170px]">
                Rule
              </th>
              {files.map((file) => (
                <th key={file} scope="col" className="pb-1 align-bottom font-semibold">
                  {/* The columns are too narrow for the names on a phone, so they run upwards. */}
                  <span className="max-sm:rotate-180 max-sm:[writing-mode:vertical-rl]">
                    {file.replace('.csv', '')}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ruleNames.map((rule, row) => (
              <tr key={rule}>
                <th scope="row" className="text-left text-[11.5px] font-medium sm:text-[13px]">
                  <code>{rule}</code>
                </th>
                {files.map((file, col) => {
                  const rows = rowsFor(rule, file)
                  return (
                    <td
                      key={file}
                      role="gridcell"
                      data-cell={`${row}-${col}`}
                      tabIndex={tabStop.row === row && tabStop.col === col ? 0 : -1}
                      aria-label={`${rule}, ${file}: ${describe(rows)}`}
                      onPointerEnter={(event) => show(row, col, event.currentTarget)}
                      onFocus={(event) => {
                        setTabStop({ row, col })
                        show(row, col, event.currentTarget)
                      }}
                      onBlur={() => setActive(null)}
                      onKeyDown={(event) => handleKeyDown(event, row, col)}
                      className={`h-8 rounded-[9px] text-center text-xs font-semibold ${rows === undefined ? `${NOT_REPORTED} cb-muted` : REPORTED}`}
                      style={rows === undefined ? undefined : { background: BANDS[bandOf(rows)].colour }}
                    >
                      {rows === undefined ? '–' : rows === 0 ? '0' : null}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>

        {active && (
          <div
            aria-hidden="true"
            className="cb-tip pointer-events-none absolute z-10 w-[190px] -translate-x-1/2 -translate-y-full rounded-[10px] px-3 py-2 text-xs"
            style={{ left: active.x, top: active.y - 6 }}
          >
            <b className="block text-[13px] font-semibold">
              {describe(rowsFor(ruleNames[active.row], files[active.col]))}
            </b>
            {ruleNames[active.row]}
            <br />
            {files[active.col]}
          </div>
        )}
      </div>

      <div className="cb-muted mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs">
        <span className="font-semibold">Rows affected (log scale)</span>
        {BANDS.map((band) => (
          <span key={band.label} className="flex items-center gap-1.5">
            <i
              aria-hidden="true"
              className={`grid h-4 w-4 place-items-center rounded-[5px] text-[10px] text-[var(--cb-text)] not-italic ${REPORTED}`}
              style={{ background: band.colour }}
            >
              {band.label === '0' && '0'}
            </i>
            {band.label}
          </span>
        ))}
        <span className="flex items-center gap-1.5">
          <i aria-hidden="true" className={`grid h-4 w-4 place-items-center rounded-[5px] text-[10px] not-italic ${NOT_REPORTED}`}>
            –
          </i>
          Not reported: the rule does not apply to that file, or it found nothing
        </span>
      </div>
    </div>
  )
}
