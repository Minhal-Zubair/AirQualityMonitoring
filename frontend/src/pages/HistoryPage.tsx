import { useEffect, useMemo, useState } from 'react'
import { Download, History, RefreshCw } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import StatusPill from '../components/StatusPill'
import { api } from '../api/client'
import { useLiveUpdates } from '../contexts/LiveUpdatesContext'
import type { ApiRecord } from '../api/client'

const PAGE_SIZE = 25
function display(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'number') return Number.isFinite(value) ? value.toLocaleString() : '—'
  if (typeof value === 'string' || typeof value === 'boolean') return String(value)
  return '—'
}
function timestamp(record: ApiRecord): string {
  const value = record.event_time || record.timestamp
  if (typeof value !== 'string') return '—'
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString()
}
function csvCell(value: unknown): string {
  const text = value === null || value === undefined ? '' : String(value)
  return `"${text.replace(/"/g, '""')}"`
}
function exportCsv(records: ApiRecord[]) {
  const columns = ['city', 'pollutant', 'value', 'unit', 'event_time', 'timestamp', 'data_type', 'source_type', 'record_id']
  const rows = [columns.join(','), ...records.map((record) => columns.map((key) => csvCell(record[key])).join(','))]
  const blob = new Blob(['\uFEFF', rows.join('\r\n')], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `airpulse-history-${new Date().toISOString().slice(0, 10)}.csv`
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export default function HistoryPage() {
  const { revision } = useLiveUpdates()
  const [cities, setCities] = useState<string[]>([])
  const [pollutants, setPollutants] = useState<string[]>([])
  const [city, setCity] = useState('')
  const [pollutant, setPollutant] = useState('')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [records, setRecords] = useState<ApiRecord[]>([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [loaded, setLoaded] = useState(false)
  const [refreshSeconds, setRefreshSeconds] = useState(10)

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([api.cities(controller.signal), api.overview(controller.signal)])
      .then(([cityResult, overview]) => {
        setCities((cityResult.items || []).map((item) => item.name).filter(Boolean))
        setPollutants(overview.pollutants || [])
      })
      .catch(() => { /* Filters remain usable if metadata is unavailable. */ })
    return () => controller.abort()
  }, [])

  const query = useMemo(() => ({ city, pollutant, start, end }), [city, pollutant, start, end])
  async function load(nextOffset = 0) {
    if (start && end && start > end) {
      setError('Start date must be earlier than or equal to end date.')
      return
    }
    setLoading(true); setError(null)
    try {
      const result = await api.history(query, nextOffset, PAGE_SIZE)
      setRecords(result.items || [])
      setTotal(result.pagination?.total ?? result.count ?? result.items?.length ?? 0)
      setOffset(nextOffset)
      setLoaded(true)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load historical records.')
      setRecords([]); setTotal(0); setLoaded(true)
    } finally { setLoading(false) }
  }
  // Load the first page automatically when History opens.
  useEffect(() => {
    void load(0)
  }, [])

  useEffect(() => {
    if (revision > 0 && loaded) void load(offset)
  }, [revision])

  // Refresh records using the interval selected by the user.
  useEffect(() => {
    if (!loaded) return
    const timer = window.setInterval(() => {
      void load(offset)
    }, refreshSeconds * 1000)
    return () => window.clearInterval(timer)
  }, [loaded, query, offset, refreshSeconds])

  const pageNumber = Math.floor(offset / PAGE_SIZE) + 1
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE))

  return <>
    <section className="page-heading">
      <div><div className="eyebrow">PERSISTED TIME-SERIES RECORDS</div><h1>Historical trends</h1><p className="page-subtitle">Filter stored observations by date, city and pollutant, then export the returned records.</p></div>
      <div className="heading-meta"><StatusPill label={error ? 'History request issue' : loading ? 'Loading history' : loaded ? 'History API queried' : 'Ready to query'} tone={error ? 'warning' : loading ? 'neutral' : 'good'} /><span>Module 17 · History &amp; Export</span></div>
    </section>
    {error && <section className="notice-panel notice-error" role="alert"><div><strong>History could not be loaded</strong><p>{error}</p></div></section>}
    <section className="metric-grid" aria-label="Historical records summary">
      <MetricCard label="Matching records" value={loaded ? total.toLocaleString() : '—'} detail="Total reported by history API" icon="◷" />
      <MetricCard label="Rows on this page" value={loaded ? records.length.toLocaleString() : '—'} detail={`Maximum ${PAGE_SIZE} rows per page`} icon="▤" />
      <MetricCard label="Current page" value={loaded ? `${pageNumber} / ${pageCount}` : '—'} detail="Based on API pagination metadata" icon="↔" />
      <MetricCard label="Export scope" value="Current page" detail="CSV contains only rows currently loaded" icon="⇩" />
    </section>
    <section className="panel m17-filter-panel">
      <div className="panel-heading"><div><h2>History filters</h2><p>Date filters use your browser's local timezone and are sent to the API as UTC boundaries.</p></div><History size={20} /></div>
      <form className="m17-filters" onSubmit={(event) => { event.preventDefault(); load(0) }}>
        <label>Start date<input type="date" value={start} onChange={(event) => setStart(event.target.value)} /></label>
        <label>End date<input type="date" value={end} onChange={(event) => setEnd(event.target.value)} /></label>
        <label>City<select value={city} onChange={(event) => setCity(event.target.value)}><option value="">All cities</option>{cities.map((name) => <option key={name} value={name}>{name}</option>)}</select></label>
        <label>Auto-refresh (seconds)<input type="number" min="5" max="3600" value={refreshSeconds} onChange={(event) => setRefreshSeconds(Math.min(3600, Math.max(5, Number(event.target.value) || 5)))} /></label>
        <label>Pollutant<select value={pollutant} onChange={(event) => setPollutant(event.target.value)}><option value="">All pollutants</option>{pollutants.map((name) => <option key={name} value={name}>{name}</option>)}</select></label>
        <div className="m17-actions"><button className="refresh-button" type="submit" disabled={loading}><RefreshCw size={14} /> Apply filters</button><button className="refresh-button" type="button" onClick={() => exportCsv(records)} disabled={!records.length}><Download size={14} /> Export current page CSV</button></div>
      </form>
    </section>
    <section className="panel m17-history-panel">
      <div className="panel-heading"><div><h2>Historical observations</h2><p>{loaded ? `${total.toLocaleString()} matching records reported by API` : 'Apply filters to request historical records'}</p></div><History size={20} /></div>
      {loading && records.length === 0 ? <div className="table-empty">Loading historical records…</div> : !loaded ? <div className="table-empty">Choose filters and apply them to load historical observations.</div> : records.length === 0 ? <div className="table-empty">No historical records match these filters. No values are generated for empty results.</div> : <div className="table-scroll"><table className="observations-table"><thead><tr><th>City</th><th>Pollutant</th><th>Value</th><th>Unit</th><th>Recorded</th><th>Data type</th></tr></thead><tbody>{records.map((record, index) => <tr key={record.record_id || `${record.city}-${record.pollutant}-${index}`}><td>{display(record.city)}</td><td>{display(record.pollutant)}</td><td>{display(record.value)}</td><td>{display(record.unit)}</td><td>{timestamp(record)}</td><td>{display(record.data_type || record.source_type)}</td></tr>)}</tbody></table></div>}
      <div className="m17-pagination"><span>{loaded ? `Showing ${records.length ? offset + 1 : 0}–${offset + records.length} of ${total}` : 'No query yet'}</span><div><button type="button" className="refresh-button" disabled={!loaded || loading || offset === 0} onClick={() => load(Math.max(0, offset - PAGE_SIZE))}>Previous</button><button type="button" className="refresh-button" disabled={!loaded || loading || offset + PAGE_SIZE >= total} onClick={() => load(offset + PAGE_SIZE)}>Next</button></div></div>
    </section>
    <section className="m17-integrity-note"><strong>Data integrity &amp; export note</strong><p>Only records returned by the existing history API are displayed. CSV export includes the currently loaded page (up to {PAGE_SIZE} rows), not every matching record. Missing fields remain blank; timestamps and data types are not inferred.</p></section>
    <footer className="page-footer">AirPulse Pakistan <span>·</span> M17 Historical Trends <span>·</span> Persisted records only</footer>
  </>
}
