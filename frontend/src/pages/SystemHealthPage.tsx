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
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

export default function SystemHealthPage() {
  const [snapshot, setSnapshot] = useState<SystemResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const refresh = useCallback(async (signal?: AbortSignal) => {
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
    const timer = window.setInterval(() => void refresh(), 15000)
    return () => { controller.abort(); window.clearInterval(timer) }
  }, [refresh])

  return <>
    <section className="page-heading">
      <div><div className="eyebrow">PLATFORM OBSERVABILITY</div><h1>System health</h1><p className="page-subtitle">Live service checks with supporting evidence and explicit unknown states.</p></div>
      <div className="heading-meta"><StatusPill label={error ? 'Health API issue' : loading ? 'Checking services' : 'Health snapshot loaded'} tone={error ? 'warning' : snapshot ? 'good' : 'neutral'} /><span>Module 20 · System Health</span></div>
    </section>
    {error && <section className="notice-panel notice-error" role="alert"><div><strong>System health could not be refreshed</strong><p>{error}</p></div></section>}
    <section className="m20-toolbar">
      <div><strong>Last health check</strong><span>{formatTime(snapshot?.observed_at_utc)} · Refresh interval: 15 seconds</span></div>
      <button className="refresh-button" type="button" onClick={() => void refresh()} disabled={loading}><RefreshCw size={14} /> Refresh now</button>
    </section>
    <section className="m20-health-grid" aria-label="Component health status">
      {components.map(({ key, label, description, icon: Icon }) => {
        const status = snapshot?.components?.[key] || 'unknown'
        const detail = snapshot?.details?.[key]
        const metrics = detail?.metrics ? Object.entries(detail.metrics) : []
        return <article className="panel m20-health-card" key={key}>
          <div className="m20-health-card-top"><span className="m20-health-icon"><Icon size={19} /></span><StatusPill label={labelFor(status)} tone={toneFor(status)} /></div>
          <h2>{label}</h2>
          <p>{description}</p>
          <div className="m20-health-evidence"><strong>Evidence</strong><span>{detail?.basis || 'No health evidence returned by the API.'}</span></div>
          {metrics.length > 0 && <div className="m20-health-evidence"><strong>Live metrics</strong><span>{metrics.map(([name, value]) => `${metricLabel(name)}: ${formatMetric(value)}`).join(' · ')}</span></div>}
        </article>
      })}
    </section>
    <section className="m20-provenance-note m20-unknown-note"><strong>How to read service states</strong><p>Available means the probe succeeded. Degraded means the service responds but has a partial, stale or inactive pipeline state. Unavailable means a configured live probe failed. Unknown means there is not enough evidence; it does not mean the service is down.</p></section>
    <footer className="page-footer">AirPulse Pakistan <span>·</span> M20 System Health <span>·</span> Live probes and persisted evidence</footer>
  </>
}
