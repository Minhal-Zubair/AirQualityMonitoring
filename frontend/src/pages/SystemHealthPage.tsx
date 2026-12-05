import { useCallback, useEffect, useState } from 'react'
import { Activity, Database, Radio, RefreshCw, Server, Wifi } from 'lucide-react'
import StatusPill from '../components/StatusPill'
import { observabilityApi, type SystemResponse } from '../api/observability'

const components = [
  { key: 'api', label: 'FastAPI service', description: 'Current request is being served by the API.', icon: Server },
  { key: 'database', label: 'SQLite database', description: 'Repository availability probe.', icon: Database },
  { key: 'kafka', label: 'Kafka broker', description: 'Broker connection health is not currently probed.', icon: Radio },
  { key: 'spark', label: 'Spark runtime', description: 'Active Spark application health is not currently probed.', icon: Activity },
  { key: 'collector', label: 'Data collector', description: 'Collector heartbeat and last successful fetch are not exposed.', icon: Wifi },
  { key: 'websocket', label: 'WebSocket updates', description: 'Active client/connection health is not currently measured.', icon: Wifi },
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

function formatTime(value?: string) {
  if (!value) return 'Not reported'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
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
    return () => {
      controller.abort()
      window.clearInterval(timer)
    }
  }, [refresh])

  return <>
    <section className="page-heading">
      <div><div className="eyebrow">PLATFORM OBSERVABILITY</div><h1>System health</h1><p className="page-subtitle">Service checks with explicit evidence and unknown states.</p></div>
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
        const detail = snapshot?.details?.[key]?.basis
        return <article className="panel m20-health-card" key={key}>
          <div className="m20-health-card-top"><span className="m20-health-icon"><Icon size={19} /></span><StatusPill label={labelFor(status)} tone={toneFor(status)} /></div>
          <h2>{label}</h2>
          <p>{description}</p>
          <div className="m20-health-evidence"><strong>Evidence</strong><span>{detail || 'No health evidence returned by the API.'}</span></div>
        </article>
      })}
    </section>

    <section className="m20-provenance-note m20-unknown-note"><strong>How to read “Unknown”</strong><p>Unknown means the application has no live probe or heartbeat for that component. It does not mean the service is down. Only API request handling and the database availability check are currently measured here; Kafka, Spark, collector and WebSocket remain unverified.</p></section>
    <footer className="page-footer">AirPulse Pakistan <span>·</span> M20 System Health <span>·</span> No inferred service states</footer>
  </>
}
