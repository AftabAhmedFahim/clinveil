/**
 * The page title. Its letters slide up from behind a mask; screen readers get
 * the plain text from aria-label.
 * Adapted from Corbel by Code And Chill (MIT)
 * https://21st.dev/@codeandchill/components/corbel-sales-dashboard
 */
import { motion } from 'motion/react'
import { EASE_OUT } from './motion'

export function RiseTitle({ text }: { text: string }) {
  return (
    <h1
      aria-label={text}
      className="overflow-hidden pb-1 text-[28px] leading-[1.1] font-semibold tracking-[-0.025em] whitespace-pre lg:text-[34px]"
    >
      {[...text].map((letter, i) => (
        <motion.span
          key={i}
          aria-hidden="true"
          className="inline-block"
          initial={{ y: '110%' }}
          animate={{ y: 0 }}
          transition={{ duration: 0.7, ease: EASE_OUT, delay: i * 0.02 }}
        >
          {letter}
        </motion.span>
      ))}
    </h1>
  )
}
