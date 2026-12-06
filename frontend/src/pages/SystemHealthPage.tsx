import { useCallback, useEffect, useState } from 'react'
import { Activity, Database, Radio, RefreshCw, Server, Wifi } from 'lucide-react'
import StatusPill from '../components/StatusPill'
import { observabilityApi, type SystemResponse } from '../api/observability'

const components = [
  { key: 'api', label: 'FastAPI service', description: 'Current request is being served by the API.', icon: Server },
  { key: 'database', label: 'SQLite database', description: 'Read-only database availability check.', icon: Database },
  { key: 'kafka', label: 'Kafka broker', description: 'Broker connection and topic-list probe.', icon: Radio },
  { key: 'spark', label: 'Spark runtime', description: 'M8, M10 and M11 Spark application telemetry.', icon: Activity },
  { key: 'collector', label: 'Data collector', description: 'Persisted collector-cycle success and freshness.', icon: Wifi },
  { key: 'websocket', label: 'WebSocket updates', description: 'Live endpoint and connected-client counter.', icon: Wifi },
] as const

function labelFor(status?: string) {
  if (status === 'available') return 'Available'
  if (status === 'unavailable') return 'Unavailable'
  if (status === 'degraded') return 'Degraded'
  return 'Unknown'
}
function toneFor(status?: string): 'good' | 'warning' | 'neutral' {
  if (status === 'available') return 'good'
  if (status === 'unavailable' || status === 'degraded') return 'warning'
  return 'neutral'
}
function formatTime(value?: unknown) {
  if (typeof value !== 'string' || !value) return 'Not reported'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}
function metricLabel(key: string) {
  return key.replace(/_/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}
function formatMetric(value: unknown): string {
  if (value === null || value === undefined || value === '') return 'Not reported'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  return String(value)
}

function MetricValue({ value }: { value: unknown }) {
  if (typeof value === 'string' && /^[\\[{]/.test(value.trim())) {
    try {
      const parsed: unknown = JSON.parse(value)
      if (typeof parsed === 'object' && parsed !== null) {
        return <MetricValue value={parsed} />
      }
    } catch {
      // Keep the original value if it is not valid JSON.
    }
  }

  if (Array.isArray(value)) {
    return (
      <div className="m20-metric-records">
        {value.map((item, index) => (
          <div className="m20-metric-record" key={index}>
            {typeof item === 'object' && item !== null
              ? Object.entries(item).map(([name, nestedValue]) => (
                  <div className="m20-metric-field" key={name}>
                    <span>{metricLabel(name)}</span>
                    <strong><MetricValue value={nestedValue} /></strong>
                  </div>
                ))
              : <strong>{formatMetric(item)}</strong>}
          </div>
        ))}
      </div>
    )
  }

  if (typeof value === 'object' && value !== null) {
    return (
      <div className="m20-metric-nested">
        {Object.entries(value).map(([name, nestedValue]) => (
          <div className="m20-metric-field" key={name}>
            <span>{metricLabel(name)}</span>
            <strong><MetricValue value={nestedValue} /></strong>
          </div>
        ))}
      </div>
    )
  }

  return <>{formatMetric(value)}</>
}

export default function SystemHealthPage() {
  const [snapshot, setSnapshot] = useState<SystemResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const refresh = useCallback(async (signal?: AbortSignal) => {
    setLoading(true)
    setError(null)
    try {
      const result = await observabilityApi.system(signal)
      setSnapshot(result)
      setError(null)
    } catch (reason) {
      if (!signal?.aborted) setError(reason instanceof Error ? reason.message : 'Unable to query system health.')
    } finally {
      if (!signal?.aborted) setLoading(false)
    }
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    void refresh(controller.signal)
    const timer = window.setInterval(() => void refresh(controller.signal), 15000)
    return () => { controller.abort(); window.clearInterval(timer) }
  }, [refresh])

  const statuses = Object.values(snapshot?.components || {})
  const hasServiceIssue = statuses.some((status) => status === 'unavailable' || status === 'degraded')
  const hasUnknown = statuses.length === 0 || statuses.some((status) => status === 'unknown')
  const snapshotLabel = error
    ? 'Health API issue'
    : loading
      ? 'Checking services'
      : !snapshot
        ? 'No health evidence'
        : hasServiceIssue
          ? 'Service issue detected'
          : hasUnknown
            ? 'Some checks unknown'
            : 'All checks available'
  const snapshotTone = error || hasServiceIssue ? 'warning' : loading || !snapshot || hasUnknown ? 'neutral' : 'good'

  return <>
    <section className="page-heading">
      <div><div className="eyebrow">PLATFORM OBSERVABILITY</div><h1>System health</h1><p className="page-subtitle">Live service checks with supporting evidence.</p></div>
      <div className="heading-meta"><StatusPill label={snapshotLabel} tone={snapshotTone} /><span>Module 20 · System Health</span></div>
    </section>
    {error && <section className="notice-panel notice-error" role="alert"><div><strong>System health could not be refreshed</strong><p>{error}</p></div></section>}
    <section className="m20-toolbar m20-health-toolbar">
      <div><strong>Last check</strong><span>{formatTime(snapshot?.observed_at_utc)} · auto-refresh 15 s</span></div>
      <button className="refresh-button" type="button" onClick={() => void refresh()} disabled={loading}><RefreshCw size={14} /> Refresh now</button>
    </section>
    <section className="m20-health-grid" aria-label="Component health status">
      {components.map(({ key, label, description, icon: Icon }) => {
        const status = snapshot?.components?.[key] || 'unknown'
        const detail = snapshot?.details?.[key]
        const metrics = detail?.metrics ? Object.entries(detail.metrics) : []
        const isGroup = (value: unknown) => typeof value === 'object' && value !== null
        const isWide = (value: unknown) => isGroup(value) || (typeof value === 'string' && value.length > 16)
        return <article className={`panel m20-health-card m20-health-card-${key} m20-health-card--${status}`} key={key}>
          <header className="m20-health-card-top">
            <span className="m20-health-icon"><Icon size={17} /></span>
            <h2 title={description}>{label}</h2>
            <StatusPill label={labelFor(status)} tone={toneFor(status)} />
          </header>
          <p className="m20-health-basis">{detail?.basis || 'No health evidence returned by the API.'}</p>
          {metrics.length > 0 && (
            <div className="m20-metric-grid" aria-label={`${label} metrics`}>
              {metrics.map(([name, value]) => (
                <div className={`m20-metric-item${isWide(value) ? ' m20-metric-wide' : ''}${isGroup(value) ? ' m20-metric-group' : ''}`} key={name}>
                  <span>{metricLabel(name)}</span>
                  <strong><MetricValue value={value} /></strong>
                </div>
              ))}
            </div>
          )}
        </article>
      })}
    </section>
    <section className="m20-provenance-note m20-unknown-note m20-legend" aria-label="Status legend">
      <span><b>Available</b> probe succeeded</span>
      <span><b>Degraded</b> responding, partial or stale</span>
      <span><b>Unavailable</b> configured probe failed</span>
      <span><b>Unknown</b> not enough evidence (not “down”)</span>
    </section>
    <footer className="page-footer">AirPulse Pakistan <span>·</span> M20 System Health <span>·</span> Live probes and persisted evidence</footer>
  </>
}
