import { useEffect, useRef } from 'react'
import { api, type ApiRecord } from '../api/client'

const POLL_INTERVAL_MS = 10_000
const MAX_ALERTS_PER_POLL = 100

function getAlertId(record: ApiRecord): string | null {
  const id = record.record_id ?? record.alert_id
  return id === undefined || id === null || id === '' ? null : String(id)
}

function getField(record: ApiRecord, key: string): unknown {
  const direct = record[key]
  if (direct !== undefined && direct !== null) return direct
  const payload = record.payload
  if (payload && typeof payload === 'object' && !Array.isArray(payload)) {
    return (payload as Record<string, unknown>)[key]
  }
  return undefined
}

function asText(value: unknown): string {
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '—'
}

/**
 * Mounted once at application level so alert polling continues while users
 * navigate between dashboard pages. It intentionally does not request
 * notification permission; the user opts in from the Alerts page.
 */
export default function AlertNotificationMonitor() {
  const seenIds = useRef<Set<string> | null>(null)
  const polling = useRef(false)

  useEffect(() => {
    let active = true

    const poll = async () => {
      if (polling.current) return
      polling.current = true
      try {
        const response = await api.alerts(0, MAX_ALERTS_PER_POLL)
        if (!active) return

        const items = response.items ?? []
        if (seenIds.current === null) {
          seenIds.current = new Set(items.map(getAlertId).filter((id): id is string => id !== null))
          return
        }

        const seen = seenIds.current
        for (const record of [...items].reverse()) {
          const id = getAlertId(record)
          if (!id || seen.has(id)) continue
          seen.add(id)

          if (typeof window !== 'undefined' && 'Notification' in window && Notification.permission === 'granted') {
            const city = asText(getField(record, 'city'))
            const pollutant = asText(getField(record, 'pollutant')).toUpperCase()
            const average = asText(getField(record, 'average_value'))
            const unit = asText(getField(record, 'unit'))
            const threshold = asText(getField(record, 'configured_threshold'))
            const notification = new Notification('New AirPulse alert', {
              body: `${city}: ${pollutant} average ${average} ${unit}; project threshold ${threshold} ${unit}.`,
              tag: id,
            })
            notification.onclick = () => window.focus()
          }
        }

        // Keep memory bounded during long-running dashboard sessions.
        if (seen.size > 2_000) {
          seenIds.current = new Set([...seen].slice(-1_000))
        }
      } catch {
        // Temporary API/network errors are retried on the next polling cycle.
      } finally {
        polling.current = false
      }
    }

    void poll()
    const timer = window.setInterval(() => void poll(), POLL_INTERVAL_MS)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [])

  return null
}
