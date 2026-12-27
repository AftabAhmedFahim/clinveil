import { useEffect, useState } from 'react'
import { fetchHealth } from '../../api'
import { Badge } from '../States'

const CHECK_EVERY_MS = 30_000

/** Asks /api/health now and every 30 seconds. Pauses while the browser tab is hidden. */
export function ApiStatus() {
  const [online, setOnline] = useState<boolean | null>(null)

  useEffect(() => {
    let active = true
    let timer: number | undefined

    const check = async () => {
      const ok = await fetchHealth().then(
        (health) => health.status === 'ok',
        () => false,
      )
      if (active) setOnline(ok)
    }
    const startOrPause = () => {
      window.clearInterval(timer)
      if (document.hidden) return
      void check()
      timer = window.setInterval(check, CHECK_EVERY_MS)
    }

    startOrPause()
    document.addEventListener('visibilitychange', startOrPause)
    return () => {
      active = false
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', startOrPause)
    }
  }, [])

  return (
    <div role="status">
      {online === null && <Badge tone="neutral">Checking API</Badge>}
      {online === true && <Badge tone="good" blink>API online</Badge>}
      {online === false && <Badge tone="bad">API offline</Badge>}
    </div>
  )
}
