import { useEffect, useMemo, useState } from 'react'
import { Activity, Database, RefreshCw, Wind, MapPin, Radio, Layers3, ArrowUpRight, CircleHelp } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import StatusPill from '../components/StatusPill'
import MapPanel from '../components/MapPanel'
import { api, getApiBase } from '../api/client'
import type { ApiRecord, HealthResponse, MapPoint, OverviewResponse } from '../api/client'

function displayValue(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'number') return Number.isFinite(value) ? value.toLocaleString() : '—'
  if (typeof value === 'string' || typeof value === 'boolean') return String(value)
  return '—'
}

function recordTime(record: ApiRecord): string {
  const value = record.event_time || record.timestamp
  if (typeof value !== 'string') return 'Time unavailable'
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString()
}

export default function OverviewPage() {
  const [overview, setOverview] = useState<OverviewResponse | null>(null)
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [mapPoints, setMapPoints] = useState<MapPoint[]>([])
  const [latest, setLatest] = useState<ApiRecord[]>([])
  const [latestTotal, setLatestTotal] = useState(0)
  const [city, setCity] = useState('')
  const [pollutant, setPollutant] = useState('')
  const [loading, setLoading] = useState(true)
  const [mapLoading, setMapLoading] = useState(true)
  const [apiError, setApiError] = useState<string | null>(null)
  const [mapError, setMapError] = useState<string | null>(null)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setLoading(true)
    setApiError(null)
    Promise.all([api.overview(controller.signal), api.health(controller.signal)])
      .then(([overviewData, healthData]) => {
        if (!active) return
        setOverview(overviewData)
        setHealth(healthData)
        setLastUpdated(new Date())
      })
      .catch((error: unknown) => {
        if (!active || (error instanceof DOMException && error.name === 'AbortError')) return
        setApiError(error instanceof Error ? error.message : 'Unable to reach the API')
        setHealth(null)
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setMapLoading(true)
    setMapError(null)
    api.map(controller.signal)
      .then((result) => { if (active) setMapPoints(result.items || []) })
      .catch((error: unknown) => {
        if (!active || (error instanceof DOMException && error.name === 'AbortError')) return
        setMapError(error instanceof Error ? error.message : 'Unable to load map data')
      })
      .finally(() => { if (active) setMapLoading(false) })
    return () => { active = false; controller.abort() }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    api.latest(city, pollutant, controller.signal)
      .then((result) => {
        if (!active) return
        setLatest(result.items || [])
        setLatestTotal(result.pagination?.total ?? result.items?.length ?? 0)
      })
      .catch((error: unknown) => {
        if (!active || (error instanceof DOMException && error.name === 'AbortError')) return
        setLatest([])
        setLatestTotal(0)
      })
    return () => { active = false; controller.abort() }
  }, [city, pollutant])

  const cities = useMemo(() => overview?.cities || [], [overview])
  const pollutants = useMemo(() => overview?.pollutants || [], [overview])
  const filteredMapPoints = useMemo(
    () => city ? mapPoints.filter((point) => point.city === city) : mapPoints,
    [mapPoints, city],
  )
  const pollutantSample = useMemo(() => {
    const counts = new Map<string, number>()
    latest.forEach((record) => {
      const name = typeof record.pollutant === 'string' ? record.pollutant.toUpperCase() : 'UNKNOWN'
      counts.set(name, (counts.get(name) || 0) + 1)
    })
    return [...counts.entries()].sort((a, b) => b[1] - a[1])
  }, [latest])
  const maxPollutantCount = Math.max(1, ...pollutantSample.map(([, count]) => count))

  return (
    <>
      <section className="page-heading overview-heading">
        <div>
          <div className="eyebrow">AIRPULSE / NATIONAL MONITOR</div>
          <h1>Pakistan air quality overview</h1>
          <p className="page-subtitle">Understand what is stored, where observations are available, and whether the data service is responding.</p>
        </div>
        <div className="heading-meta">
          <StatusPill label={health?.status === 'ok' ? 'API connected' : health ? 'Database degraded' : 'API not verified'} tone={health?.status === 'ok' ? 'good' : 'warning'} />
          <span>{lastUpdated ? `Last checked ${lastUpdated.toLocaleTimeString()}` : 'Waiting for API response'}</span>
        </div>
      </section>

      <section className="overview-hero">
        <div className="overview-hero-copy">
          <span className="hero-kicker"><Radio size={14} /> MONITORING WORKSPACE</span>
          <h2>Your air-quality data, <em>at a glance.</em></h2>
          <p>Explore stored observations from monitored cities. This dashboard reports available records; it does not turn record counts into an AQI or health-risk score.</p>
          <div className="hero-meta-row">
            <span><span className="hero-live-dot" /> {health?.status === 'ok' ? 'API responding' : 'API status not confirmed'}</span>
            <span><Database size={13} /> {overview?.data_source || 'Source not confirmed'}</span>
          </div>
        </div>
        <div className="hero-orbit" aria-hidden="true"><div className="orbit-ring orbit-ring-one"/><div className="orbit-ring orbit-ring-two"/><div className="orbit-core"><Wind size={42}/><span>AIR<br/>PULSE</span></div><i className="orbit-dot orbit-dot-one"/><i className="orbit-dot orbit-dot-two"/></div>
        <div className="hero-stats">
          <div><strong>{loading ? '—' : displayValue(cities.length)}</strong><span>cities</span></div>
          <div><strong>{loading ? '—' : displayValue(overview?.record_count)}</strong><span>stored records</span></div>
          <div><strong>{mapLoading ? '—' : displayValue(mapPoints.length)}</strong><span>map points</span></div>
        </div>
      </section>

      {apiError && (
        <section className="notice-panel notice-error" role="alert">
          <div className="notice-icon"><Database size={19} /></div>
          <div><strong>Could not load overview data</strong><p>{apiError}. Check that the FastAPI backend is running and the configured API URL is correct.</p></div>
        </section>
      )}
      {!apiError && overview?.note && (
        <section className="notice-panel">
          <div className="notice-icon"><Database size={19} /></div>
          <div><strong>Database availability notice</strong><p>{overview.note}</p></div>
        </section>
      )}

      <section className="overview-section-title">
        <div><span className="section-kicker">LIVE DATA SNAPSHOT</span><h2>What is in your dataset?</h2><p>These totals describe stored records, not measured pollution severity.</p></div>
        <button className="refresh-button overview-refresh" onClick={() => window.location.reload()} type="button"><RefreshCw size={14}/> Refresh overview</button>
      </section>

      <section className="metric-grid overview-metrics" aria-label="National air quality metrics">
        <MetricCard label="Monitored cities" value={loading ? '…' : displayValue(cities.length)} detail="Distinct city names in stored records" icon="⌖" />
        <MetricCard label="Stored observations" value={loading ? '…' : displayValue(overview?.record_count)} detail="Records persisted in the database" icon="◷" />
        <MetricCard label="Pollutant types" value={loading ? '…' : displayValue(pollutants.length)} detail="Distinct pollutant labels returned" icon="◈" />
        <MetricCard label="Mapped records" value={mapLoading ? '…' : displayValue(mapPoints.length)} detail="Observations with valid coordinates" icon="◎" />
      </section>

      <section className="overview-visual-grid">
        <div className="panel pollutant-chart-panel">
          <div className="panel-heading"><div><span className="section-kicker">SAMPLE BREAKDOWN</span><h2>Pollutant records</h2><p>Count of records in the latest API response — not concentration values.</p></div><span className="chart-icon"><Layers3 size={19}/></span></div>
          {latest.length === 0 ? <div className="chart-empty">Pollutant breakdown will appear when the latest-record API returns data.</div> : <div className="pollutant-chart">{pollutantSample.map(([name, count], index) => <div className="pollutant-chart-row" key={name}><div className="pollutant-chart-label"><strong>{name}</strong><span>{count} records</span></div><div className="pollutant-track"><span className={`pollutant-fill pollutant-fill-${index % 5}`} style={{width: `${(count / maxPollutantCount) * 100}%`}}/></div></div>)}</div>}
          <div className="chart-footnote"><CircleHelp size={13}/> Based on {latest.length} records returned by the latest endpoint.</div>
        </div>
        <aside className="panel overview-status-card">
          <div className="panel-heading"><div><span className="section-kicker">SERVICE CHECK</span><h2>System connection</h2><p>What the app has actually verified</p></div><span className="chart-icon"><Activity size={19}/></span></div>
          <div className="service-check-row"><span><i className={health ? 'service-dot is-up' : 'service-dot'}/> REST API</span><StatusPill label={health ? 'Responding' : apiError ? 'Unavailable' : 'Checking'} tone={health ? 'good' : 'warning'}/></div>
          <div className="service-check-row"><span><i className={health?.database === 'available' ? 'service-dot is-up' : 'service-dot'}/> Database</span><StatusPill label={health?.database || 'Unknown'} tone={health?.database === 'available' ? 'good' : 'warning'}/></div>
          <div className="service-check-row"><span><i className="service-dot"/> Kafka / Spark</span><span className="not-checked">Not probed</span></div>
          <p className="status-explainer">A working API/database response does not confirm Kafka, Spark, collector or WebSocket health.</p>
          <span className="api-address">API: {getApiBase()}</span>
        </aside>
      </section>

      <section className="overview-lower-grid">
        <MapPanel points={filteredMapPoints} loading={mapLoading} error={mapError} />
        <aside className="panel city-coverage-panel">
          <div className="panel-heading"><div><span className="section-kicker">COVERAGE</span><h2>Monitored cities</h2><p>City names present in the stored dataset</p></div><MapPin size={20}/></div>
          {cities.length ? <div className="city-chip-grid">{cities.map((name) => <button type="button" className={`city-chip ${city === name ? 'selected' : ''}`} key={name} onClick={() => setCity(city === name ? '' : name)}><MapPin size={13}/>{name}<ArrowUpRight size={12}/></button>)}</div> : <div className="chart-empty">No city names returned yet.</div>}
          <p className="city-filter-note">{city ? `Latest observations filtered to ${city}.` : 'Select a city to filter the latest observations below.'}</p>
        </aside>
      </section>

      <section className="panel latest-panel">
        <div className="panel-heading latest-heading">
          <div><h2>Latest stored observations</h2><p>{latestTotal.toLocaleString()} matching records reported by the API</p></div>
          <Wind size={19} />
        </div>
        <div className="filter-row">
          <label>City
            <select value={city} onChange={(event) => setCity(event.target.value)}>
              <option value="">All cities</option>
              {cities.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>
          </label>
          <label>Pollutant
            <select value={pollutant} onChange={(event) => setPollutant(event.target.value)}>
              <option value="">All pollutants</option>
              {pollutants.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>
          </label>
        </div>
        {latest.length === 0 ? (
          <div className="table-empty">No stored observations match these filters, or the latest-record endpoint is unavailable.</div>
        ) : (
          <div className="table-scroll">
            <table className="observations-table">
              <thead><tr><th>City</th><th>Pollutant</th><th>Value</th><th>Recorded</th></tr></thead>
              <tbody>
                {latest.map((record, index) => (
                  <tr key={record.record_id || `${record.city}-${record.pollutant}-${index}`}>
                    <td>{displayValue(record.city)}</td>
                    <td>{displayValue(record.pollutant)}</td>
                    <td>{displayValue(record.value)} {typeof record.unit === 'string' ? record.unit : ''}</td>
                    <td>{recordTime(record)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <footer className="page-footer">AirPulse Pakistan <span>·</span> M15 Overview &amp; Map <span>·</span> Displaying stored API records only</footer>
    </>
  )
}
