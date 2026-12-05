import { useCallback, useEffect, useRef, useState } from 'react'
import { Bell, RefreshCw, ShieldAlert } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import StatusPill from '../components/StatusPill'
import { api } from '../api/client'
import type { ApiRecord } from '../api/client'

const PAGE_SIZE = 25

function value(record: ApiRecord, key: string): unknown {
  const direct = record[key]
  if (direct !== undefined && direct !== null && direct !== '') return direct
  const payload = record.payload
  if (payload && typeof payload === 'object' && !Array.isArray(payload)) {
    return (payload as Record<string, unknown>)[key]
  }
  return undefined
}

function display(input: unknown): string {
  if (input === null || input === undefined || input === '') return '—'
  if (typeof input === 'string' || typeof input === 'number' || typeof input === 'boolean') return String(input)
  return '—'
}

function alertId(record: ApiRecord, index: number): string {
  return String(record.record_id ?? value(record, 'alert_id') ?? index)
}

function recordedAt(record: ApiRecord): string {
  const raw = value(record, 'window_end') ?? value(record, 'stored_at_utc')
  if (typeof raw !== 'string') return '—'
  const date = new Date(raw)
  return Number.isNaN(date.getTime()) ? raw : date.toLocaleString()
}

function alertStatus(record: ApiRecord): string {
  return value(record, 'alert_type') === 'WINDOW_AVERAGE_THRESHOLD_EXCEEDED'
    ? 'Threshold exceeded'
    : 'Other alert event'
}

function alertDescription(record: ApiRecord): string {
  const pollutant = display(value(record, 'pollutant')).toUpperCase()
  const average = display(value(record, 'average_value'))
  const threshold = display(value(record, 'configured_threshold'))
  const unit = display(value(record, 'unit'))
  return `${pollutant} average ${average} ${unit} exceeded configured threshold ${threshold} ${unit}`
}

export default function AlertsPage() {
  const [records, setRecords] = useState<ApiRecord[]>([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [notificationPermission, setNotificationPermission] =
    useState<NotificationPermission | 'unsupported'>(() =>
      typeof window !== 'undefined' && 'Notification' in window
        ? Notification.permission
        : 'unsupported'
    )

  const seenAlertIds = useRef<Set<string> | null>(null)

  const load = useCallback(async (nextOffset = 0, checkNewAlerts = false) => {
    setLoading(true)
    setError(null)

    try {
      const result = await api.alerts(nextOffset, PAGE_SIZE)
      const incoming = result.items || []

      // First successful response establishes the baseline.
      // Existing alerts will not trigger desktop notifications.
      if (seenAlertIds.current === null) {
        seenAlertIds.current = new Set(
          incoming.map((record, index) => alertId(record, index))
        )
      } else {
        const seen = seenAlertIds.current

        incoming.forEach((record, index) => {
          const id = alertId(record, index)

          if (checkNewAlerts && nextOffset === 0 && !seen.has(id)) {
            if (
              typeof window !== 'undefined' &&
              'Notification' in window &&
              Notification.permission === 'granted'
            ) {
              const city = display(value(record, 'city'))
              const pollutant = display(value(record, 'pollutant')).toUpperCase()
              const average = display(value(record, 'average_value'))
              const unit = display(value(record, 'unit'))
              const threshold = display(value(record, 'configured_threshold'))

              new Notification('New AirPulse alert', {
                body: `${city}: ${pollutant} average ${average} ${unit}; configured threshold ${threshold} ${unit}.`,
                tag: id,
              })
            }
          }

          seen.add(id)
        })
      }

      setRecords(incoming)
      setTotal(result.pagination?.total ?? result.count ?? incoming.length)
      setOffset(nextOffset)
      setLoaded(true)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load alerts.')
      setRecords([])
      setTotal(0)
      setLoaded(true)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load(0)
  }, [load])

  // Check for new persisted alerts every 10 seconds.
  useEffect(() => {
    if (!loaded) return

    const timer = window.setInterval(() => {
      void load(offset, true)
    }, 10_000)

    return () => window.clearInterval(timer)
  }, [loaded, load, offset])

  const enableNotifications = async () => {
    if (!('Notification' in window)) {
      setNotificationPermission('unsupported')
      return
    }

    if (Notification.permission === 'granted') {
      setNotificationPermission('granted')
      return
    }

    if (Notification.permission === 'denied') {
      setNotificationPermission('denied')
      return
    }

    const permission = await Notification.requestPermission()
    setNotificationPermission(permission)
  }

  const thresholdExceeded = records.filter(
    (record) => value(record, 'alert_type') === 'WINDOW_AVERAGE_THRESHOLD_EXCEEDED'
  ).length

  const otherAlerts = records.length - thresholdExceeded

  const notificationLabel =
    notificationPermission === 'granted'
      ? 'Notifications enabled'
      : notificationPermission === 'denied'
        ? 'Notifications blocked in browser settings'
        : notificationPermission === 'unsupported'
          ? 'Browser notifications unavailable'
          : 'Enable browser notifications'

  return <>
    <section className="page-heading">
      <div>
        <div className="eyebrow">PERSISTED ALERT EVENTS</div>
        <h1>Air quality alerts</h1>
        <p className="page-subtitle">
          Review alert events stored in the air-quality-alerts stream. No alert is generated by this page.
        </p>
      </div>
      <div className="heading-meta">
        <StatusPill
          label={error ? 'Alerts request issue' : loading ? 'Loading alerts' : loaded ? 'Alerts API queried' : 'Ready'}
          tone={error ? 'warning' : loading ? 'neutral' : 'good'}
        />
        <span>Module 18 · Alerts</span>
      </div>
    </section>

    {error && (
      <section className="notice-panel notice-error" role="alert">
        <div><strong>Alerts could not be loaded</strong><p>{error}</p></div>
      </section>
    )}

    <section className="metric-grid" aria-label="Alert summary">
      <MetricCard label="Matching alerts" value={loaded ? total.toLocaleString() : '—'} detail="Total reported by alerts API" icon="!" />
      <MetricCard label="Threshold alerts on page" value={loaded ? thresholdExceeded.toLocaleString() : '—'} detail="Stored threshold-exceeded events" icon="▲" />
      <MetricCard label="Other alert events" value={loaded ? otherAlerts.toLocaleString() : '—'} detail="Other stored alert event types" icon="◈" />
      <MetricCard label="Rows on this page" value={loaded ? records.length.toLocaleString() : '—'} detail={`Maximum ${PAGE_SIZE} records per page`} icon="▤" />
    </section>

    <section className="panel m18-panel">
      <div className="panel-heading">
        <div>
          <h2>Stored alert events</h2>
          <p>Source topic: <code>air-quality-alerts</code> · API pagination is respected.</p>
        </div>
        <button
          type="button"
          className="refresh-button"
          onClick={() => void enableNotifications()}
          aria-label={notificationLabel}
          title={notificationLabel}
        >
          <Bell size={18} />
          {notificationPermission === 'granted' ? 'Notifications enabled' : 'Enable notifications'}
        </button>
      </div>

      {notificationPermission === 'denied' && (
        <div className="table-empty">
          Notifications are blocked by your browser. Allow them in the site settings beside the localhost address.
        </div>
      )}

      {notificationPermission === 'unsupported' && (
        <div className="table-empty">
          This browser does not support desktop notifications.
        </div>
      )}

      {loading ? (
        <div className="table-empty">Loading stored alerts…</div>
      ) : !loaded ? (
        <div className="table-empty">Alerts have not been requested yet.</div>
      ) : records.length === 0 ? (
        <div className="table-empty">
          No alert records are currently stored. This is an empty result, not confirmation that air quality is safe.
        </div>
      ) : (
        <div className="table-scroll">
          <table className="observations-table">
            <thead>
              <tr>
                <th>City</th>
                <th>Severity</th>
                <th>Alert</th>
                <th>Pollutant</th>
                <th>Recorded</th>
                <th>Record ID</th>
              </tr>
            </thead>
            <tbody>
              {records.map((record, index) => {
                const status = alertStatus(record)
                return (
                  <tr key={alertId(record, index)}>
                    <td>{display(value(record, 'city'))}</td>
                    <td><span className="m18-severity">{status}</span></td>
                    <td>{alertDescription(record)}</td>
                    <td>{display(value(record, 'pollutant'))}</td>
                    <td>{recordedAt(record)}</td>
                    <td>{display(record.record_id ?? value(record, 'alert_id'))}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      <div className="m18-pagination">
        <span>{loaded ? `Showing ${records.length ? offset + 1 : 0}–${offset + records.length} of ${total}` : 'No query yet'}</span>
        <div>
          <button type="button" className="refresh-button" disabled={!loaded || loading || offset === 0} onClick={() => void load(Math.max(0, offset - PAGE_SIZE))}>Previous</button>
          <button type="button" className="refresh-button" disabled={!loaded || loading || offset + PAGE_SIZE >= total} onClick={() => void load(offset + PAGE_SIZE)}>Next</button>
          <button type="button" className="refresh-button" disabled={loading} onClick={() => void load(offset)}><RefreshCw size={14} /> Refresh</button>
        </div>
      </div>
    </section>

    <section className="m18-integrity-note">
      <ShieldAlert size={18} />
      <div>
        <strong>Alert interpretation</strong>
        <p>
          Only events returned by the backend are shown. The configured threshold is a project alert setting,
          not an official health-risk classification. An empty alert list does not mean the monitored cities have no pollution risk.
        </p>
      </div>
    </section>

    <footer className="page-footer">AirPulse Pakistan <span>·</span> M18 Alerts <span>·</span> Persisted events only</footer>
  </>
}
