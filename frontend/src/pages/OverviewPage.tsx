import { useEffect, useMemo, useState } from 'react'
import { Activity, Database, RefreshCw, Wind } from 'lucide-react'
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

  return (
    <>
      <section className="page-heading">
        <div>
          <div className="eyebrow">NATIONAL AIR QUALITY MONITOR</div>
          <h1>Pakistan overview</h1>
          <p className="page-subtitle">A unified view of stored air-quality observations across monitored cities.</p>
        </div>
        <div className="heading-meta">
          <StatusPill label={health?.status === 'ok' ? 'API connected' : health ? 'Database degraded' : 'API not verified'} tone={health?.status === 'ok' ? 'good' : 'warning'} />
          <span>Module 15 · Overview &amp; map</span>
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

      <section className="section-heading">
        <div><h2>National snapshot</h2><p>Values are read from the M12 REST API and stored records.</p></div>
        <span className="date-chip">{lastUpdated ? `Updated ${lastUpdated.toLocaleTimeString()}` : loading ? 'Loading API data' : 'Awaiting API data'}</span>
      </section>

      <section className="metric-grid" aria-label="National air quality metrics">
        <MetricCard label="Cities in records" value={loading ? '…' : displayValue(cities.length)} detail="Distinct stored city names" icon="⌖" />
        <MetricCard label="Stored observations" value={loading ? '…' : displayValue(overview?.record_count)} detail="Records in M11 SQLite table" icon="◷" />
        <MetricCard label="Pollutants found" value={loading ? '…' : displayValue(pollutants.length)} detail="Distinct pollutant labels" icon="◈" />
        <MetricCard label="Mapped locations" value={mapLoading ? '…' : displayValue(mapPoints.length)} detail="API records with coordinates" icon="◎" />
      </section>

      <section className="overview-grid">
        <MapPanel points={filteredMapPoints} loading={mapLoading} error={mapError} />
        <aside className="panel overview-side">
          <div className="panel-heading"><div><h2>Connection status</h2><p>REST API and database check</p></div><Activity size={19} /></div>
          <div className="activity-row"><span>REST API</span><StatusPill label={health ? 'Responding' : apiError ? 'Unavailable' : 'Checking'} tone={health ? 'good' : 'warning'} /></div>
          <div className="activity-row"><span>Database</span><StatusPill label={health?.database || 'Unknown'} tone={health?.database === 'available' ? 'good' : 'warning'} /></div>
          <div className="activity-row"><span>Data source</span><span className="plain-status">{overview?.data_source || 'Not confirmed'}</span></div>
          <div className="activity-row"><span>WebSocket</span><StatusPill label="Not checked in M15" /></div>
          <p className="side-note">Kafka, Spark and collector health are not inferred from database availability.</p>
          <button className="refresh-button" onClick={() => window.location.reload()} type="button"><RefreshCw size={14} /> Refresh dashboard</button>
          <span className="api-address">API: {getApiBase()}</span>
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
