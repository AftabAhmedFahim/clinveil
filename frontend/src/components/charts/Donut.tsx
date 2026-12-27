/**
 * Parts of a whole, true to scale. Corbel leaves a fixed gap between slices,
 * which would hide a very small slice, so here the slices touch. The legend
 * always shows the exact count and share.
 * Adapted from Corbel by Code And Chill (MIT)
 * https://21st.dev/@codeandchill/components/corbel-sales-dashboard
 */
import { motion, useReducedMotion } from 'motion/react'
import { useState } from 'react'
import { formatNumber, formatPercent } from '../../format'
import { EASE_IN_OUT } from '../ui/motion'

/** One colour per input file. Neighbouring slices differ in hue, not only in shade. */
const COLOURS = ['var(--cb-file-1)', 'var(--cb-file-2)', 'var(--cb-file-3)', 'var(--cb-file-4)']

export interface DonutPart {
  label: string
  value: number
}

export function Donut({ parts, totalLabel }: { parts: DonutPart[]; totalLabel: string }) {
  const [active, setActive] = useState<string | null>(null)
  const reduceMotion = useReducedMotion()
  const total = parts.reduce((sum, part) => sum + part.value, 0)

  let before = 0
  const slices = parts.map((part, i) => {
    const slice = { ...part, colour: COLOURS[i % COLOURS.length], start: before, share: total ? part.value / total : 0 }
    before += slice.share
    return slice
  })
  const fade = (label: string) => (active === null || active === label ? 1 : 0.35)

  return (
    <div className="flex flex-wrap items-center justify-center gap-x-8 gap-y-5">
      <div className="relative w-[176px] flex-none">
        <svg viewBox="0 0 160 160" className="block w-full" aria-hidden="true">
          <circle cx="80" cy="80" r="62" fill="none" stroke="var(--cb-well)" strokeWidth={20} />
          {slices.map((slice) => (
            <g key={slice.label} transform={`rotate(${slice.start * 360 - 90} 80 80)`}>
              <motion.circle
                cx="80"
                cy="80"
                r="62"
                fill="none"
                stroke={slice.colour}
                strokeWidth={20}
                initial={reduceMotion ? false : { pathLength: 0 }}
                animate={{ pathLength: slice.share }}
                transition={{ duration: 0.9, ease: EASE_IN_OUT }}
                style={{ opacity: fade(slice.label) }}
                onPointerEnter={() => setActive(slice.label)}
                onPointerLeave={() => setActive(null)}
              />
            </g>
          ))}
        </svg>
        <p className="pointer-events-none absolute inset-0 grid place-content-center text-center">
          <b className="text-[19px] leading-tight font-semibold tracking-[-0.02em]">{formatNumber(total)}</b>
          <span className="cb-muted text-xs">{totalLabel}</span>
        </p>
      </div>

      <ul className="min-w-[250px] flex-1">
        {slices.map((slice) => (
          <li
            key={slice.label}
            onPointerEnter={() => setActive(slice.label)}
            onPointerLeave={() => setActive(null)}
            className="flex items-center gap-2.5 border-b border-[var(--cb-line)] py-2 text-[13px] last:border-b-0"
          >
            <i aria-hidden="true" className="h-3 w-3 flex-none rounded-[4px]" style={{ background: slice.colour }} />
            <span className="cb-muted flex-1">{slice.label}</span>
            <b className="font-semibold">{formatNumber(slice.value)}</b>
            <span className="cb-muted w-14 text-right">{formatPercent(slice.value, total)}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}
