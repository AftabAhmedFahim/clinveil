/**
 * A section that rises into place when a page opens. Higher `order` lands later.
 * Adapted from Corbel by Code And Chill (MIT)
 * https://21st.dev/@codeandchill/components/corbel-sales-dashboard
 */
import { motion } from 'motion/react'
import type { ReactNode } from 'react'
import { EASE_OUT } from './motion'

export function Land({
  order = 0,
  className,
  label,
  children,
}: {
  order?: number
  className: string
  label: string
  children: ReactNode
}) {
  return (
    <motion.section
      aria-label={label}
      className={className}
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, ease: EASE_OUT, delay: order * 0.06 }}
    >
      {children}
    </motion.section>
  )
}
