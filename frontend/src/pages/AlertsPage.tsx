import { useCallback, useEffect, useState } from 'react'
import { Bell, RefreshCw, BellRing } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import StatusPill from '../components/StatusPill'
import { api } from '../api/client'
import { useLiveUpdates } from '../contexts/LiveUpdatesContext'
import type { ApiRecord } from '../api/client'

const PAGE_SIZE = 25
const THRESHOLD_ALERT = 'WINDOW_AVERAGE_THRESHOLD_EXCEEDED'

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
  const raw = value(record, 'window_end') ?? value(record, 'stored_at_utc') ?? record.event_time
  if (typeof raw !== 'string') return '—'
  const date = new Date(raw)
  return Number.isNaN(date.getTime()) ? raw : date.toLocaleString()
}

function thresholdComparison(record: ApiRecord): { label: string; className: string } {
  if (value(record, 'alert_type') !== THRESHOLD_ALERT) {
    return { label: 'Event', className: '' }
  }
  const average = Number(value(record, 'average_value'))
  const threshold = Number(value(record, 'configured_threshold'))
  if (!Number.isFinite(average) || !Number.isFinite(threshold) || threshold <= 0) {
    return { label: 'Threshold exceeded', className: 'is-moderate' }
  }
  const ratio = average / threshold
  if (ratio >= 3) return { label: '≥ 3× configured threshold', className: 'is-high' }
  if (ratio >= 2) return { label: '≥ 2× configured threshold', className: 'is-high' }
  if (ratio >= 1.5) return { label: '≥ 1.5× configured threshold', className: 'is-moderate' }
  return { label: 'Above configured threshold', className: 'is-moderate' }
}

function alertDescription(record: ApiRecord): string {
  if (value(record, 'alert_type') !== THRESHOLD_ALERT) {
    return display(value(record, 'alert_type'))
  }
  const pollutant = display(value(record, 'pollutant')).toUpperCase()
  const average = display(value(record, 'average_value'))
  const maximum = display(value(record, 'maximum_value'))
  const threshold = display(value(record, 'configured_threshold'))
  const unit = display(value(record, 'unit'))
  return `${pollutant} average ${average} ${unit} (max ${maximum} ${unit}) vs project threshold ${threshold} ${unit}`
}

export default function AlertsPage() {
  const { connectionStatus, revision } = useLiveUpdates()
  const [records, setRecords] = useState<ApiRecord[]>([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notificationPermission, setNotificationPermission] =
    useState<NotificationPermission | 'unsupported'>(() =>
      typeof window !== 'undefined' && 'Notification' in window ? Notification.permission : 'unsupported'
    )
  const [testNotice, setTestNotice] = useState<string | null>(null)

  const load = useCallback(async (nextOffset = 0) => {
    setLoading(true)
    setError(null)
    try {
      const result = await api.alerts(nextOffset, PAGE_SIZE)
      const incoming = result.items || []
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
  }, [load, revision])

  const enableNotifications = async () => {
    if (!('Notification' in window)) {
      setNotificationPermission('unsupported')
      return
    }
    if (Notification.permission === 'default') {
      const permission = await Notification.requestPermission()
      setNotificationPermission(permission)
    } else {
      setNotificationPermission(Notification.permission)
    }
  }

  const sendTestNotification = () => {
    if (!('Notification' in window) || Notification.permission !== 'granted') {
      setTestNotice('Allow browser notifications first.')
      return
    }
    const notification = new Notification('AirPulse notification test', {
      body: 'Browser notifications are working while the dashboard is open.',
      tag: 'airpulse-notification-test',
    })
    notification.onclick = () => window.focus()
    setTestNotice('Test notification sent.')
  }

  const thresholdExceeded = records.filter(
    (record) => value(record, 'alert_type') === THRESHOLD_ALERT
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
        <div className="eyebrow">PERSISTED ALERTS · WEBSOCKET UPDATES</div>
        <h1>Air quality alerts</h1>
        <p className="page-subtitle">
          Monitor persisted, operator-configured threshold events across monitored cities.
        </p>
      </div>
      <div className="heading-meta">
        <StatusPill label={error ? 'Alerts request issue' : loading ? 'Loading alerts' : connectionStatus === 'connected' ? 'WebSocket connected' : 'REST refresh mode'} tone={error ? 'warning' : loading ? 'neutral' : connectionStatus === 'connected' ? 'good' : 'neutral'} />
        <span>Module 18 · Alerts · WebSocket event updates</span>
      </div>
    </section>

    {error && <section className="notice-panel notice-error" role="alert"><div><strong>Alerts could not be loaded</strong><p>{error}</p></div></section>}

    <section className="metric-grid" aria-label="Alert summary">
      <MetricCard label="Total stored alerts" value={loaded ? total.toLocaleString() : '—'} detail="Total reported by alerts API" icon="!" />
      <MetricCard label="Threshold events on page" value={loaded ? thresholdExceeded.toLocaleString() : '—'} detail="Persisted M10 threshold-exceeded events" icon="▲" />
      <MetricCard label="Other alert events" value={loaded ? otherAlerts.toLocaleString() : '—'} detail="Other event types on this page" icon="◈" />
      <MetricCard label="Rows on this page" value={loaded ? records.length.toLocaleString() : '—'} detail={`Maximum ${PAGE_SIZE} records per page`} icon="▤" />
    </section>

    <section className="panel m18-panel">
      <div className="panel-heading">
        <div>
          <h2>Stored alert events</h2>
          <p>Source topic: <code>air-quality-alerts</code> · refreshed on persisted-record updates.</p>
        </div>
        <div className="m18-notification-actions">
          <button type="button" className="refresh-button" onClick={() => void enableNotifications()} title={notificationLabel}>
            <Bell size={16} /> {notificationPermission === 'granted' ? 'Notifications enabled' : 'Enable notifications'}
          </button>
          <button type="button" className="refresh-button" onClick={sendTestNotification} disabled={notificationPermission !== 'granted'}>
            <BellRing size={16} /> Test notification
          </button>
        </div>
      </div>

      {notificationPermission === 'denied' && <div className="table-empty">Notifications are blocked. Allow them in your browser site settings.</div>}
      {notificationPermission === 'unsupported' && <div className="table-empty">Desktop notifications are not supported by this browser.</div>}
      {testNotice && <div className="m18-test-notice" role="status">{testNotice}</div>}

      {loading ? <div className="table-empty">Loading stored alerts…</div>
        : !loaded ? <div className="table-empty">Alerts have not been requested yet.</div>
          : records.length === 0 ? <div className="table-empty">No alert records found.</div>
            : <div className="table-scroll">
              <table className="observations-table">
                <thead><tr><th>City</th><th>Threshold relation</th><th>Alert details</th><th>Recorded</th><th>Source / type</th></tr></thead>
                <tbody>
                  {records.map((record, index) => {
                    const comparison = thresholdComparison(record)
                    return <tr key={alertId(record, index)}>
                      <td>{display(value(record, 'city'))}</td>
                      <td><span className={`m18-severity ${comparison.className}`}>{comparison.label}</span></td>
                      <td>{alertDescription(record)}<div className="m18-window">{display(value(record, 'window_start'))} – {display(value(record, 'window_end'))}</div></td>
                      <td>{recordedAt(record)}</td>
                      <td><strong>{display(value(record, 'provider'))}</strong><div className="m18-window">{display(value(record, 'data_type'))}</div></td>
                    </tr>
                  })}
                </tbody>
              </table>
            </div>}

      <div className="m18-pagination">
        <span>{loaded ? `Showing ${records.length ? offset + 1 : 0}–${offset + records.length} of ${total}` : 'No query yet'}</span>
        <div>
          <button type="button" className="refresh-button" disabled={!loaded || loading || offset === 0} onClick={() => void load(Math.max(0, offset - PAGE_SIZE))}>Previous</button>
          <button type="button" className="refresh-button" disabled={!loaded || loading || offset + PAGE_SIZE >= total} onClick={() => void load(offset + PAGE_SIZE)}>Next</button>
          <button type="button" className="refresh-button" disabled={loading} onClick={() => void load(offset)}><RefreshCw size={14} /> Refresh</button>
        </div>
      </div>
    </section>


  </>
}
