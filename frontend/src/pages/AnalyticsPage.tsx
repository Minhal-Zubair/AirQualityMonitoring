import { useEffect, useMemo, useState } from 'react'
import { BarChart3, Database, RefreshCw } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import StatusPill from '../components/StatusPill'
import { api } from '../api/client'
import type { AnalyticsResponse } from '../api/client'

export default function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setLoading(true)
    setError(null)
    api.analytics(controller.signal)
      .then((result) => { if (active) setData(result) })
      .catch((reason: unknown) => {
        if (!active || (reason instanceof DOMException && reason.name === 'AbortError')) return
        setError(reason instanceof Error ? reason.message : 'Unable to load analytics')
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [])

  const rows = useMemo(() => Object.entries(data?.records_by_pollutant || {}).sort((a, b) => b[1] - a[1]), [data])
  const maxCount = Math.max(1, ...rows.map(([, count]) => count))
  const pollutantCount = rows.length

  return (
    <>
      <section className="page-heading">
        <div><div className="eyebrow">STORED-RECORD ANALYSIS</div><h1>Air quality analytics</h1><p className="page-subtitle">A transparent summary of pollutant record counts currently available in the database.</p></div>
        <div className="heading-meta"><StatusPill label={error ? 'Analytics unavailable' : loading ? 'Loading analytics' : 'API response received'} tone={error ? 'warning' : loading ? 'neutral' : 'good'} /><span>Module 16 · Analytics</span></div>
      </section>
      {error && <section className="notice-panel notice-error" role="alert"><div className="notice-icon"><Database size={19} /></div><div><strong>Could not load analytics</strong><p>{error}. Confirm that the M12 FastAPI backend is running.</p></div></section>}
      {data?.note && <section className="notice-panel"><div className="notice-icon"><Database size={19} /></div><div><strong>How to read these results</strong><p>{data.note}</p></div></section>}
      <section className="metric-grid" aria-label="Analytics summary">
        <MetricCard label="Records sampled" value={loading ? '…' : (data?.records_sampled ?? 0).toLocaleString()} detail="Up to 500 records from API response" icon="◷" />
        <MetricCard label="Pollutant categories" value={loading ? '…' : String(pollutantCount)} detail="Distinct pollutant labels in sample" icon="◈" />
        <MetricCard label="Analytics source" value="M12 API" detail="GET /api/v1/analytics" icon="⌁" />
        <MetricCard label="AQI calculation" value="Not shown" detail="No AQI derived from record counts" icon="—" />
      </section>
      <section className="panel m16-analytics-panel">
        <div className="panel-heading"><div><h2>Records by pollutant</h2><p>Counts from the API sample; these are not pollutant concentrations.</p></div><BarChart3 size={20} /></div>
        {loading ? <div className="table-empty">Loading pollutant counts…</div> : rows.length === 0 ? <div className="table-empty">No pollutant-grouped records were returned. The chart will populate when stored records are available.</div> : (
          <div className="m16-bars" role="img" aria-label="Horizontal bar chart of stored record counts by pollutant">
            {rows.map(([name, count]) => <div className="m16-bar-row" key={name}><div className="m16-bar-label"><strong>{name}</strong><span>{count.toLocaleString()} records</span></div><div className="m16-bar-track"><div className="m16-bar-fill" style={{ width: `${(count / maxCount) * 100}%` }} /></div></div>)}
          </div>
        )}
        <div className="m16-analytics-foot"><span>Sample size: {loading ? '—' : (data?.records_sampled ?? 0).toLocaleString()}</span><button className="refresh-button" type="button" onClick={() => window.location.reload()}><RefreshCw size={14} /> Refresh analytics</button></div>
      </section>
      <section className="m16-integrity-note"><strong>Data integrity note</strong><p>This module visualizes only the counts returned by the existing read-only analytics endpoint. It does not calculate AQI, infer pollution severity, create time trends, or fill missing measurements. A larger historical analytics view requires suitable persisted time-series records and a separate API contract.</p></section>
      <footer className="page-footer">AirPulse Pakistan <span>·</span> M16 Air Quality Analytics <span>·</span> No synthetic values</footer>
    </>
  )
}
