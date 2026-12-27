/**
 * Page tabs with a dark pill that stretches toward the new tab.
 *
 * How it works: a second copy of the labels, light text on a dark background,
 * lies exactly on top of the real buttons. A clip-path hides all of it except
 * the area over the current tab. Moving the clip's left and right edges at
 * different speeds makes the pill stretch, and each label changes colour
 * exactly where the pill's edge crosses it.
 *
 * Adapted from Corbel by Code And Chill (MIT)
 * https://21st.dev/@codeandchill/components/corbel-sales-dashboard
 */
import { animate, motion, useMotionValue, useReducedMotion, useTransform } from 'motion/react'
import { useCallback, useEffect, useLayoutEffect, useRef } from 'react'
import { EASE_IN_OUT, EASE_OUT } from './motion'

const LABEL_CLASS = 'rounded-full px-4 py-2.5 text-[13.5px] font-semibold whitespace-nowrap'

export function PillTabs<T extends string>({
  items,
  value,
  onSelect,
  label,
}: {
  items: { id: T; label: string }[]
  value: T
  onSelect: (id: T) => void
  label: string
}) {
  const track = useRef<HTMLDivElement>(null)
  const placed = useRef(false)
  const left = useMotionValue(0)
  const right = useMotionValue(0)
  const clipPath = useTransform(
    [left, right],
    ([l, r]: number[]) => `inset(4px ${r}px 4px ${l}px round 999px)`,
  )
  const reduceMotion = useReducedMotion()

  const placePill = useCallback(
    (animated: boolean) => {
      const box = track.current
      const tab = box?.querySelector<HTMLElement>('[aria-current="page"]')
      if (!box || !tab) return
      const nextLeft = tab.offsetLeft
      const nextRight = box.offsetWidth - tab.offsetLeft - tab.offsetWidth
      if (animated && placed.current && !reduceMotion) {
        const movingRight = nextLeft > left.get()
        const lead = { duration: 0.36, ease: EASE_OUT }
        const trail = { duration: 0.55, ease: EASE_IN_OUT }
        animate(left, nextLeft, movingRight ? trail : lead)
        animate(right, nextRight, movingRight ? lead : trail)
      } else {
        left.jump(nextLeft)
        right.jump(nextRight)
      }
      placed.current = true
    },
    [left, right, reduceMotion],
  )

  useLayoutEffect(() => placePill(true), [placePill, value])

  // The tabs change width when the window or the text size changes.
  useEffect(() => {
    if (!track.current) return
    const observer = new ResizeObserver(() => placePill(false))
    observer.observe(track.current)
    return () => observer.disconnect()
  }, [placePill])

  return (
    <nav
      aria-label={label}
      className="rounded-full bg-[var(--cb-surface)] shadow-[inset_0_0_0_1px_var(--cb-line-2)]"
    >
      <div ref={track} className="relative flex gap-0.5 p-1">
        {items.map((item) => (
          <button
            key={item.id}
            type="button"
            aria-current={item.id === value ? 'page' : undefined}
            onClick={() => onSelect(item.id)}
            className={`${LABEL_CLASS} transition-colors hover:bg-[var(--cb-well)]`}
          >
            {item.label}
          </button>
        ))}
        <motion.div
          aria-hidden="true"
          style={{ clipPath }}
          className="pointer-events-none absolute inset-0 flex gap-0.5 bg-[var(--cb-pill)] p-1 text-[var(--cb-on-pill)]"
        >
          {items.map((item) => (
            <span key={item.id} className={LABEL_CLASS}>
              {item.label}
            </span>
          ))}
        </motion.div>
      </div>
    </nav>
  )
}
