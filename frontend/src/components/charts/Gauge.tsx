/**
 * A half-circle gauge for "part of total". The figure is shown at once with two
 * decimals; only the arc and its knob animate.
 * Adapted from Corbel by Code And Chill (MIT)
 * https://21st.dev/@codeandchill/components/corbel-sales-dashboard
 */
import { animate, motion, useMotionValue, useReducedMotion, useTransform } from 'motion/react'
import { useEffect } from 'react'
import { formatNumber, formatPercent } from '../../format'
import { EASE_IN_OUT } from '../ui/motion'

const CENTRE = { x: 120, y: 125 }
const RADIUS = 90
const ARC = 'M30 125 A90 90 0 0 1 210 125'
const ARC_LENGTH = Math.PI * RADIUS
const LAST_TICK = 30

/** Point at `share` (0 = left end, 1 = right end) on a half circle. */
function pointAt(share: number, radius: number) {
  const angle = Math.PI * (1 - share)
  return { x: CENTRE.x + radius * Math.cos(angle), y: CENTRE.y - radius * Math.sin(angle) }
}

export function Gauge({ label, part, total }: { label: string; part: number; total: number }) {
  const share = total > 0 ? part / total : 0
  const reduceMotion = useReducedMotion()
  const drawn = useMotionValue(0)
  // One dash as long as the share, then a gap longer than the arc.
  const dash = useTransform(drawn, (value) => `${value * ARC_LENGTH} ${ARC_LENGTH * 2}`)
  const knobX = useTransform(drawn, (value) => pointAt(value, RADIUS).x)
  const knobY = useTransform(drawn, (value) => pointAt(value, RADIUS).y)

  useEffect(() => {
    if (reduceMotion) {
      drawn.set(share)
      return
    }
    const controls = animate(drawn, share, { duration: 1.2, ease: EASE_IN_OUT })
    return () => controls.stop()
  }, [drawn, share, reduceMotion])

  return (
    <div className="mx-auto w-full max-w-[290px]">
      <div className="relative">
        <svg viewBox="0 0 240 142" className="block w-full" aria-hidden="true">
          <defs>
            <linearGradient id="gauge-gradient">
              <stop offset="0" stopColor="var(--cb-heat-2)" />
              <stop offset="1" stopColor="var(--cb-primary)" />
            </linearGradient>
          </defs>
          {Array.from({ length: LAST_TICK + 1 }, (_, i) => {
            const inner = pointAt(i / LAST_TICK, 104)
            const outer = pointAt(i / LAST_TICK, i % 5 === 0 ? 113 : 109)
            return (
              <line
                key={i}
                x1={inner.x}
                y1={inner.y}
                x2={outer.x}
                y2={outer.y}
                stroke="var(--cb-primary)"
                strokeWidth={2}
                strokeLinecap="round"
                opacity={i / LAST_TICK <= share ? 0.85 : 0.2}
              />
            )
          })}
          <path d={ARC} fill="none" stroke="var(--cb-well)" strokeWidth={16} strokeLinecap="round" />
          <motion.path
            d={ARC}
            fill="none"
            stroke="url(#gauge-gradient)"
            strokeWidth={16}
            strokeLinecap="round"
            strokeDasharray={dash}
          />
          <motion.circle
            r={9}
            cx={knobX}
            cy={knobY}
            fill="var(--cb-surface)"
            stroke="var(--cb-primary)"
            strokeWidth={4}
          />
        </svg>
        <p className="absolute inset-x-0 bottom-1 text-center">
          <b className="block text-[34px] leading-none font-semibold tracking-[-0.035em]">
            {formatPercent(part, total)}
          </b>
          <span className="cb-muted text-[13px]">{label}</span>
        </p>
      </div>
      <p className="cb-muted mt-3 text-center text-[13px]">
        {formatNumber(part)} of {formatNumber(total)}
      </p>
    </div>
  )
}
