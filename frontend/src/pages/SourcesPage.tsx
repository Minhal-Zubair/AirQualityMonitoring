import { useCallback, useEffect, useState } from 'react'
import {
  Activity, AlertCircle, ArrowRight, CheckCircle2, CloudSun, Database,
  FileStack, RefreshCw, Server, Workflow, Zap, Clock3, AlertTriangle,
} from 'lucide-react'
import StatusPill from '../components/StatusPill'
import { api } from '../api/client'
import type { SourcesResponse, SourceLogItem } from '../api/client'

const pipeline = [
  { title: 'Weather & air model', subtitle: 'Open-Meteo / CAMS', detail: 'Modelled observations for configured Pakistani cities', icon: CloudSun, tone: 'teal' },
  { title: 'Kafka ingestion', subtitle: 'air-quality-raw', detail: 'Collector publishes and waits for broker acknowledgements', icon: Zap, tone: 'blue' },
  { title: 'Spark processing', subtitle: 'Structured Streaming', detail: 'Validation, processing and alert-window computation', icon: Workflow, tone: 'violet' },
  { title: 'Storage layer', subtitle: 'SQLite + Parquet', detail: 'Persisted processed observations and batch files', icon: Database, tone: 'green' },
]

function formatDate(value?: string | null) {
  if (!value) return 'Not recorded'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}
function statusLabel(status: SourceLogItem['status']) {
  return status === 'success' ? 'Successful' : status === 'partial' ? 'Partial' : 'Failed'
}

export default function SourcesPage() {
  const [result, setResult] = useState<SourcesResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [checkedAt, setCheckedAt] = useState<Date | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      setResult(await api.sources())
      setCheckedAt(new Date())
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load source information.')
      setCheckedAt(new Date())
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])
  useEffect(() => {
    const timer = window.setInterval(() => { void load() }, 15000)
    return () => window.clearInterval(timer)
  }, [load])

  const summary = result?.summary
  const items = result?.items ?? []
  const available = result?.available === true
  const apiResponded = Boolean(result) && !error
  const successRate = summary && summary.total_cycles > 0
    ? Math.round((summary.successful_cycles / summary.total_cycles) * 100)
    : null
  const lastSuccess = summary?.last_success_at_utc

  return <>
    <section className="sources-hero">
      <div className="sources-hero-copy">
        <div className="sources-eyebrow"><Activity size={13} /> DATA PIPELINE &amp; PROVENANCE</div>
        <h1>Know where every observation comes from.</h1>
        <p>See real collection-cycle results saved by the collector. Pipeline stages below describe the configured architecture; only source-log metrics are live telemetry.</p>
        <div className="sources-hero-meta">
          <span><span className="sources-live-dot" /> Collector telemetry</span>
          <span><CloudSun size={14} /> Modelled provider data</span>
          <span><Database size={14} /> SQLite source history</span>
        </div>
      </div>
      <div className="sources-hero-art" aria-hidden="true">
        <div className="sources-orbit orbit-a" /><div className="sources-orbit orbit-b" />
        <div className="sources-cloud"><CloudSun size={45} /></div>
        <div className="sources-orbit-node node-a"><Zap size={17} /></div>
        <div className="sources-orbit-node node-b"><Database size={17} /></div>
      </div>
    </section>

    <section className="sources-section-head">
      <div><span className="sources-kicker">SYSTEM OVERVIEW</span><h2>How AirPulse data flows</h2><p>Configured project architecture — not a live health guarantee for Kafka or Spark.</p></div>
      <button type="button" className="sources-refresh" onClick={() => void load()} disabled={loading}><RefreshCw size={15} className={loading ? 'sources-spin' : ''} /> {loading ? 'Checking…' : 'Refresh source status'}</button>
    </section>
    <section className="sources-flow" aria-label="AirPulse data pipeline">
      {pipeline.map((step, index) => {
        const Icon = step.icon
        return <div className="sources-flow-fragment" key={step.title}>
          <article className={`sources-flow-card tone-${step.tone}`}>
            <div className="sources-flow-top"><span className="sources-flow-index">0{index + 1}</span><span className="sources-flow-icon"><Icon size={21} /></span></div>
            <h3>{step.title}</h3><strong>{step.subtitle}</strong><p>{step.detail}</p>
            <span className="sources-configured-label">CONFIGURED COMPONENT</span>
          </article>
          {index < pipeline.length - 1 && <div className="sources-flow-arrow"><ArrowRight size={17} /></div>}
        </div>
      })}
    </section>

    <section className="sources-section-head sources-status-heading">
      <div><span className="sources-kicker">BACKEND RESPONSE</span><h2>Collector source telemetry</h2><p>Metrics are calculated from completed collection cycles persisted in SQLite.</p></div>
      <StatusPill label={error ? 'Request failed' : loading ? 'Refreshing' : available ? 'Logs available' : result ? 'Waiting for collector log' : 'Waiting for API'} tone={error || (result && !available) ? 'warning' : loading ? 'neutral' : 'good'} />
    </section>
    {error && <div className="sources-alert error"><AlertCircle size={19} /><div><strong>Could not read source registry</strong><p>{error}</p></div></div>}

    <section className="sources-status-grid sources-telemetry-grid">
      <article className="sources-status-card"><span className="sources-status-icon"><Database size={19} /></span><small>Logged collection cycles</small><strong>{summary ? summary.total_cycles.toLocaleString() : '—'}</strong><p>Persisted collector runs</p></article>
      <article className="sources-status-card"><span className="sources-status-icon blue"><CheckCircle2 size={19} /></span><small>Successful cycle rate</small><strong>{successRate === null ? '—' : `${successRate}%`}</strong><p>{summary ? `${summary.successful_cycles} successful · ${summary.partial_cycles} partial · ${summary.failed_cycles} failed` : 'Waiting for collection history'}</p></article>
      <article className="sources-status-card"><span className="sources-status-icon violet"><Clock3 size={19} /></span><small>Last successful collection</small><strong className="sources-date-value">{lastSuccess ? formatDate(lastSuccess) : 'Not yet recorded'}</strong><p>{checkedAt ? `API checked ${checkedAt.toLocaleTimeString()}` : 'Not checked yet'}</p></article>
      <article className="sources-status-card"><span className="sources-status-icon blue"><FileStack size={19} /></span><small>Records collected</small><strong>{summary ? summary.records_collected.toLocaleString() : '—'}</strong><p>Across logged collection cycles</p></article>
      <article className="sources-status-card"><span className="sources-status-icon"><Zap size={19} /></span><small>Kafka acknowledgements</small><strong>{summary ? summary.kafka_acknowledged.toLocaleString() : '—'}</strong><p>Producer acknowledgements, not Spark commits</p></article>
      <article className="sources-status-card"><span className="sources-status-icon violet"><Server size={19} /></span><small>Source log table</small><strong>{result ? (available ? 'Available' : 'Not initialized') : '—'}</strong><p>{apiResponded ? 'Backend API responded' : 'Awaiting backend response'}</p></article>
    </section>

    {result && !available && !error && <section className="sources-limitation">
      <div className="sources-limitation-icon"><AlertTriangle size={23} /></div>
      <div className="sources-limitation-copy"><span className="sources-kicker">COLLECTOR HAS NOT WRITTEN A LOG YET</span><h3>Source telemetry table is not initialized.</h3><p>{result.note || 'Start the updated collector or M11 persistence process. The table is created automatically; no historical cycles can be reconstructed.'}</p></div>
      <div className="sources-limitation-state"><AlertCircle size={17} /><span>Awaiting first log</span></div>
    </section>}

    {result && available && items.length === 0 && <section className="sources-limitation">
      <div className="sources-limitation-icon"><Clock3 size={23} /></div>
      <div className="sources-limitation-copy"><span className="sources-kicker">READY FOR TELEMETRY</span><h3>Source logging is initialized; no collection cycles have been recorded yet.</h3><p>Keep the updated collector running. The first completed cycle will appear here automatically.</p></div>
    </section>}

    <section className="panel sources-history-panel">
      <div className="panel-heading"><div><h2>Recent collection history</h2><p>Newest 50 persisted collection cycles · refreshed every 15 seconds</p></div><Activity size={20} /></div>
      {items.length === 0 ? <div className="table-empty">No source-log entries yet. Start the collector and wait for its first cycle to finish.</div> : <div className="table-scroll">
        <table className="observations-table">
          <thead><tr><th>Completed</th><th>Status</th><th>Requests</th><th>Records</th><th>Kafka ack</th><th>Warnings / errors</th><th>Details</th></tr></thead>
          <tbody>{items.map((item) => <tr key={item.id}>
            <td>{formatDate(item.completed_at_utc)}</td>
            <td><span className={`sources-cycle-status ${item.status}`}>{statusLabel(item.status)}</span></td>
            <td>{item.requests_made}</td><td>{item.records_collected}</td><td>{item.kafka_acknowledged}</td>
            <td>{item.warnings_count} / {item.errors_count}</td>
            <td title={item.message || ''}>{item.message || '—'}</td>
          </tr>)}</tbody>
        </table>
      </div>}
    </section>

    <section className="sources-provenance-grid">
      <article className="sources-provenance-card"><div className="sources-provenance-icon"><CloudSun size={20} /></div><div><span className="sources-kicker">PROVIDER TYPE</span><h3>Open-Meteo / CAMS</h3><p>These are <strong>modelled estimates</strong>, not measurements from government reference stations or physical ground sensors.</p></div></article>
      <article className="sources-provenance-card"><div className="sources-provenance-icon blue"><RefreshCw size={20} /></div><div><span className="sources-kicker">COLLECTOR SCHEDULE</span><h3>Configured for 5-minute polling</h3><p>The collector is configured with a 300-second interval. Provider observation timestamps may update less frequently than collection requests.</p></div></article>
      <article className="sources-provenance-card"><div className="sources-provenance-icon violet"><CheckCircle2 size={20} /></div><div><span className="sources-kicker">METRIC DEFINITIONS</span><h3>What these numbers mean</h3><p>Success rate is successful cycles divided by all logged cycles. Kafka acknowledgements confirm producer acknowledgements only, not Spark processing or database persistence.</p></div></article>
    </section>
    <footer className="page-footer">AirPulse Pakistan <span>·</span> Data Sources <span>·</span> Persisted collector telemetry</footer>
  </>
}
