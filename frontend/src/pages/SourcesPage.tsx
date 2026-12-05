import { useEffect, useState } from 'react'
import { Database, RefreshCw, Server } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import StatusPill from '../components/StatusPill'
import { api } from '../api/client'
import type { SourcesResponse } from '../api/client'

export default function SourcesPage() {
  const [result, setResult] = useState<SourcesResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function load() {
    setLoading(true)
    setError(null)
    try { setResult(await api.sources()) }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Unable to load source information.') }
    finally { setLoading(false) }
  }
  useEffect(() => { void load() }, [])

  const available = result?.available === true
  const itemCount = Array.isArray(result?.items) ? result.items.length : 0
  return <>
    <section className="page-heading">
      <div><div className="eyebrow">INGESTION &amp; PROVENANCE</div><h1>Data sources</h1><p className="page-subtitle">Inspect the source-log availability reported by the backend. This page does not assume that a provider is connected or healthy.</p></div>
      <div className="heading-meta"><StatusPill label={error ? 'Sources request issue' : loading ? 'Checking sources' : result ? (available ? 'Source logs available' : 'Source logs unavailable') : 'Ready'} tone={error || (result && !available) ? 'warning' : loading ? 'neutral' : 'good'} /><span>Module 18 · Data Sources</span></div>
    </section>
    {error && <section className="notice-panel notice-error" role="alert"><div><strong>Source information could not be loaded</strong><p>{error}</p></div></section>}
    <section className="metric-grid" aria-label="Source availability summary">
      <MetricCard label="Source-log table" value={result ? (available ? 'Available' : 'Not present') : '—'} detail="Backend-reported source_logs table status" icon="▦" />
      <MetricCard label="Exposed source entries" value={result ? itemCount.toLocaleString() : '—'} detail="Rows returned by GET /sources" icon="≡" />
      <MetricCard label="Source detail contract" value={result ? (available ? 'Not exposed' : 'Unavailable') : '—'} detail="Based on the current API response" icon="i" />
      <MetricCard label="API status" value={error ? 'Error' : loading ? 'Checking' : result ? 'Responded' : '—'} detail="Latest request to the sources endpoint" icon="↻" />
    </section>
    <section className="panel m18-panel">
      <div className="panel-heading"><div><h2>Source registry status</h2><p>Live response from <code>GET /api/v1/sources</code></p></div><Database size={20} /></div>
      {!result && !error ? <div className="table-empty">Checking source registry…</div> : result && !available ? <div className="m18-source-state"><div className="m18-source-icon"><Server size={24} /></div><div><h3>Source logs are not currently available</h3><p>{result.note || 'The backend reports that the source-log table is unavailable.'}</p><p className="m18-muted">No provider connection, last-sync time, success rate or ingestion count is claimed by this API response.</p></div></div> : result && available && itemCount === 0 ? <div className="table-empty">The source-log table is available, but this API contract returned no source entries. Detailed source rows are not exposed here.</div> : result ? <div className="table-empty">{result.items.length} source entries returned by the backend.</div> : null}
      <div className="m18-pagination"><span>Availability and notes are taken directly from the API response.</span><button type="button" className="refresh-button" disabled={loading} onClick={() => void load()}><RefreshCw size={14} /> Refresh status</button></div>
    </section>
    <section className="m18-integrity-note"><Database size={18} /><div><strong>Current backend limitation</strong><p>The current service checks whether the SQLite <code>source_logs</code> table exists. Its response returns an empty <code>items</code> array; even if the table exists, source-log rows are not exposed by the current API contract. This page reports that limitation rather than inventing provider details.</p></div></section>
    <footer className="page-footer">AirPulse Pakistan <span>·</span> M18 Data Sources <span>·</span> Backend-reported availability</footer>
  </>
}
