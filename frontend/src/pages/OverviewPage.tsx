import { useEffect, useMemo, useState } from 'react'
import { Activity, Database, RefreshCw, Wind, MapPin, Radio, Layers3, ArrowUpRight, CircleHelp } from 'lucide-react'
import { ResponsiveContainer, PieChart, Pie, Cell, Tooltip, BarChart, Bar, XAxis, YAxis, CartesianGrid } from 'recharts'
import MetricCard from '../components/MetricCard'
import StatusPill from '../components/StatusPill'
import MapPanel from '../components/MapPanel'
import { api, getApiBase } from '../api/client'
import { useLiveUpdates } from '../contexts/LiveUpdatesContext'
import type { ApiRecord, HealthResponse, MapPoint, OverviewResponse, SystemResponse } from '../api/client'
import { aggregateCityAverages } from '../utils/cityAverages'

function serviceLabel(status?: string): string {
  if (!status) return 'Checking'
  return status.charAt(0).toUpperCase() + status.slice(1)
}

function serviceTone(status?: string): 'good' | 'warning' {
  return status === 'available' ? 'good' : 'warning'
}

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

function formattedTime(value?: string | null): string {
  if (!value) return 'Not reported'
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString()
}

export default function OverviewPage() {
  const { revision } = useLiveUpdates()
  const [overview, setOverview] = useState<OverviewResponse | null>(null)
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [system, setSystem] = useState<SystemResponse | null>(null)
  const [systemError, setSystemError] = useState<string | null>(null)
  const [mapPoints, setMapPoints] = useState<MapPoint[]>([])
  const [latest, setLatest] = useState<ApiRecord[]>([])
  const [pieRecords, setPieRecords] = useState<ApiRecord[]>([])
  const [pm25Records, setPm25Records] = useState<ApiRecord[]>([])
  const [pm25Loading, setPm25Loading] = useState(true)
  const [pieLoading, setPieLoading] = useState(true)
  const [pm25Error, setPm25Error] = useState<string | null>(null)
  const [pieError, setPieError] = useState<string | null>(null)
  const [latestTotal, setLatestTotal] = useState(0)
  const [latestError, setLatestError] = useState<string | null>(null)
  const [city, setCity] = useState('')
  const [pollutant, setPollutant] = useState('')
  const [loading, setLoading] = useState(true)
  const [mapLoading, setMapLoading] = useState(true)
  const [apiError, setApiError] = useState<string | null>(null)
  const [mapError, setMapError] = useState<string | null>(null)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let active = true

    setLoading(true)
    setApiError(null)

    Promise.all([
      api.overview(controller.signal),
      api.health(controller.signal),
    ])
      .then(([overviewResult, healthResult]) => {
        if (!active) return
        setOverview(overviewResult)
        setHealth(healthResult)
        setLastUpdated(new Date())
      })
      .catch((error: unknown) => {
        if (!active || (error instanceof DOMException && error.name === 'AbortError')) return
        setApiError(error instanceof Error ? error.message : 'Unable to load overview data')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [refreshKey, revision])

  useEffect(() => {
    const controller = new AbortController()
    let active = true

    const checkSystem = () => {
      api.system(controller.signal)
        .then((result) => {
          if (!active) return
          setSystem(result)
          setSystemError(null)
        })
        .catch((error: unknown) => {
          if (!active || (error instanceof DOMException && error.name === 'AbortError')) return
          setSystem(null)
          setSystemError(error instanceof Error ? error.message : 'Unable to refresh the service check')
        })
    }

    checkSystem()
    const timer = window.setInterval(checkSystem, 15000)

    return () => { active = false; controller.abort(); window.clearInterval(timer) }
  }, [refreshKey, revision])

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setPm25Loading(true)
    setPm25Error(null)

    api.latest('', 'pm25', controller.signal, 500, 'air-quality-processed')
      .then((result) => {
        if (active) setPm25Records(result.items || [])
      })
      .catch((error: unknown) => {
        if (!active || (error instanceof DOMException && error.name === 'AbortError')) return
        setPm25Records([])
        setPm25Error(error instanceof Error ? error.message : 'Unable to load PM2.5 sample')
      })
      .finally(() => {
        if (active) setPm25Loading(false)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [refreshKey, revision])

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setPieLoading(true)
    setPieError(null)

    api.latest('', '', controller.signal, 500, 'air-quality-processed')
      .then((result) => {
        if (active) setPieRecords(result.items || [])
      })
      .catch((error: unknown) => {
        if (!active || (error instanceof DOMException && error.name === 'AbortError')) return
        setPieRecords([])
        setPieError(error instanceof Error ? error.message : 'Unable to load pollutant sample')
      })
      .finally(() => {
        if (active) setPieLoading(false)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [refreshKey, revision])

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
  }, [refreshKey, revision])

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setLatestError(null)
    api.latest(city, pollutant, controller.signal, 12, 'air-quality-processed')
      .then((result) => {
        if (!active) return
        setLatest(result.items || [])
        setLatestTotal(result.pagination?.total ?? result.items?.length ?? 0)
      })
      .catch((error: unknown) => {
        if (!active || (error instanceof DOMException && error.name === 'AbortError')) return
        setLatest([])
        setLatestTotal(0)
        setLatestError(error instanceof Error ? error.message : 'Unable to load latest observations')
      })
    return () => { active = false; controller.abort() }
  }, [city, pollutant, refreshKey, revision])

  const cities = useMemo(() => overview?.cities || [], [overview])
  const pollutants = useMemo(() => overview?.pollutants || [], [overview])
  const filteredMapPoints = useMemo(
    () => city ? mapPoints.filter((point) => point.city === city) : mapPoints,
    [mapPoints, city],
  )
  const pollutantSample = useMemo(() => {
    const counts = new Map<string, number>()
    pieRecords.forEach((record) => {
      const name = typeof record.pollutant === 'string' ? record.pollutant.toUpperCase() : 'UNKNOWN'
      counts.set(name, (counts.get(name) || 0) + 1)
    })
    return [...counts.entries()].sort((a, b) => b[1] - a[1])
  }, [pieRecords])

  const cityPm25Averages = useMemo(() => aggregateCityAverages(pm25Records), [pm25Records])
  const chartColors = ['#13a58b', '#438bd0', '#9b78cf', '#e5a34c', '#45aab2', '#d87587']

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
          <span>{lastUpdated ? `Overview loaded ${lastUpdated.toLocaleTimeString()}` : 'Waiting for API response'}</span>
          <span>Source observation: {formattedTime(overview?.latest_observation_at_utc)}</span>
          <span>Fetched: {formattedTime(overview?.latest_fetched_at_utc)} · stored: {formattedTime(overview?.latest_persisted_at_utc)}</span>
        </div>
      </section>

      <section className="overview-hero">
        <div className="overview-hero-copy">
          <span className="hero-kicker"><Radio size={14} /> MONITORING WORKSPACE</span>
          <h2>Your air-quality data, <em>at a glance.</em></h2>
          <p>Explore processed air-quality observations and verified service status for monitored cities.</p>
          <div className="hero-meta-row">
            <span><span className="hero-live-dot" /> {health?.status === 'ok' ? 'API responding' : 'API status not confirmed'}</span>
            <span><Database size={13} /> {overview?.data_source || 'Source not confirmed'}</span>
            {overview?.latest_data_type === 'MODELLED' && <span>{overview.latest_provider || 'Provider'} · model estimate, not a ground-sensor reading</span>}
          </div>
        </div>
        <div className="hero-orbit" aria-hidden="true"><div className="orbit-ring orbit-ring-one"/><div className="orbit-ring orbit-ring-two"/><div className="orbit-core"><Wind size={42}/><span>AIR<br/>PULSE</span></div><i className="orbit-dot orbit-dot-one"/><i className="orbit-dot orbit-dot-two"/></div>
        <div className="hero-stats">
          <div><strong>{loading ? '—' : displayValue(cities.length)}</strong><span>cities</span></div>
          <div><strong>{loading ? '—' : displayValue(overview?.record_count)}</strong><span>observations</span></div>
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
        <div><span className="section-kicker">LATEST STORED OBSERVATIONS</span><h2>What is in your dataset?</h2><p>Counts summarize processed observations currently stored by the API.</p></div>
        <button className="refresh-button overview-refresh" onClick={() => setRefreshKey((key) => key + 1)} disabled={loading || mapLoading || pm25Loading || pieLoading} type="button"><RefreshCw size={14}/> Refresh overview</button>
      </section>

      <section className="metric-grid overview-metrics" aria-label="National air quality metrics">
        <MetricCard label="Monitored cities" value={loading ? '…' : displayValue(cities.length)} detail="Distinct cities with processed observations" icon="⌖" />
        <MetricCard label="Stored observations" value={loading ? '…' : displayValue(overview?.record_count)} detail="Processed observations persisted in the database" icon="◷" />
        <MetricCard label="Pollutant types" value={loading ? '…' : displayValue(pollutants.length)} detail="Distinct pollutant labels returned" icon="◈" />
        <MetricCard label="Mapped records" value={mapLoading ? '…' : displayValue(mapPoints.length)} detail="Observations with valid coordinates" icon="◎" />
      </section>

      <section className="overview-visual-grid">
        <div className="panel pollutant-chart-panel">
          <div className="panel-heading"><div><span className="section-kicker">SAMPLE BREAKDOWN</span><h2>Air quality data breakdown</h2><p>Counts from the latest processed observations, independent of table filters.</p></div><span className="chart-icon"><Layers3 size={19}/></span></div>
          <div className="overview-chart-pair">
            <div className="overview-chart-card">
              <div className="mini-chart-title">Pollutant distribution</div>
              {pieLoading ? (
                <div className="chart-empty">Loading unfiltered sample...</div>
              ) : pieError ? (
                <div className="chart-empty">Could not load pollutant sample: {pieError}</div>
              ) : pieRecords.length === 0 ? (
                <div className="chart-empty">No processed observations available.</div>
              ) : (
                <>
                  <ResponsiveContainer width="100%" height={155}>
                    <PieChart>
                      <Pie
                        data={pollutantSample.map(([name, value]) => ({ name, value }))}
                        dataKey="value"
                        nameKey="name"
                        innerRadius={39}
                        outerRadius={61}
                        paddingAngle={3}
                        stroke="none"
                      >
                        {pollutantSample.map(([name], index) => (
                          <Cell key={name} fill={chartColors[index % chartColors.length]} />
                        ))}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                  <div className="mini-chart-legend">
                    {pollutantSample.map(([name, count], index) => (
                      <span key={name}>
                        <i style={{ background: chartColors[index % chartColors.length] }} />
                        {name} <b>{count}</b>
                      </span>
                    ))}
                  </div>
                </>
              )}
              <div className="chart-footnote">
                <CircleHelp size={13} />
                {pieLoading ? 'Sample size: loading' : `Sample size: ${pieRecords.length} of up to 500 processed records.`}
              </div>
            </div>

            <div className="overview-chart-card">
              <div className="mini-chart-title">Average PM2.5 by City</div>
              {pm25Loading ? (
                <div className="chart-empty">Loading PM2.5 data...</div>
              ) : pm25Error ? (
                <div className="chart-empty">Could not load PM2.5 sample: {pm25Error}</div>
              ) : cityPm25Averages.length === 0 ? (
                <div className="chart-empty">No valid PM2.5 values available.</div>
              ) : (
                <ResponsiveContainer width="100%" height={190}>
                  <BarChart
                    layout="vertical"
                    data={cityPm25Averages}
                    margin={{ top: 2, right: 16, left: 8, bottom: 2 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#edf1f4" />
                    <XAxis type="number" domain={[0, 'auto']} tick={{ fontSize: 9, fill: '#77889a' }} />
                    <YAxis type="category" dataKey="chartLabel" width={82} tick={{ fontSize: 9, fill: '#77889a' }} />
                    <Tooltip formatter={(value, _name, item) => {
                      const payload = item?.payload
                      if (typeof payload !== 'object' || payload === null) return [String(value), 'Mean PM2.5']
                      const unit = 'unit' in payload && typeof payload.unit === 'string' ? payload.unit : ''
                      const provider = 'provider' in payload && typeof payload.provider === 'string' ? payload.provider : 'source unknown'
                      const observations = 'observations' in payload && typeof payload.observations === 'number' ? payload.observations : 0
                      const dataType = 'dataType' in payload && typeof payload.dataType === 'string' ? payload.dataType : 'unknown'
                      return [`${Number(value).toFixed(2)} ${unit} · n=${observations}`, `${provider} · ${dataType}`]
                    }} />
                    <Bar dataKey="average" name="Average PM2.5" fill="#438bd0" radius={[0, 5, 5, 0]} maxBarSize={18} />
                  </BarChart>
                </ResponsiveContainer>
              )}
              <div className="chart-footnote">
                <CircleHelp size={13} />
                Mean of up to {pm25Records.length} latest processed PM2.5 observations, grouped by city, source type, provider, and unit. This is a bounded sample, not all stored history.
              </div>
            </div>
          </div>
        </div>
        <aside className="panel overview-status-card">
          <div className="panel-heading"><div><span className="section-kicker">SERVICE CHECK</span><h2>System connection</h2><p>What the app has actually verified</p></div><span className="chart-icon"><Activity size={19}/></span></div>
          {([
            ['REST API', system?.components.api, system?.details?.api?.basis],
            ['Database', system?.components.database, system?.details?.database?.basis],
            ['Kafka', system?.components.kafka, system?.details?.kafka?.basis],
            ['Spark', system?.components.spark, system?.details?.spark?.basis],
            ['Collector', system?.components.collector, system?.details?.collector?.basis],
            ['WebSocket', system?.components.websocket, system?.details?.websocket?.basis],
          ] as [string, string | undefined, string | undefined][]).map(([name, status, basis]) => (
            <div className="service-check-row" key={name} title={basis}>
              <span><i className={status === 'available' ? 'service-dot is-up' : 'service-dot'}/> {name}</span>
              <StatusPill label={serviceLabel(status)} tone={serviceTone(status)} />
            </div>
          ))}
          <p className="status-explainer" role={systemError ? 'alert' : undefined}>
            {systemError ? `Service check refresh failed: ${systemError}` : system?.note || 'Waiting for live system-health probe.'}
          </p>
          <div className="overview-probe-meta">
            <span><strong>Last probe</strong> {system?.observed_at_utc ? new Date(system.observed_at_utc).toLocaleTimeString() : 'Not yet verified'}</span>
            <span><strong>API</strong> <code>{getApiBase()}</code></span>
          </div>
        </aside>
      </section>

      <section className="overview-lower-grid">
        <MapPanel points={filteredMapPoints} loading={mapLoading} error={mapError} />
        <aside className="panel city-coverage-panel">
          <div className="panel-heading"><div><span className="section-kicker">COVERAGE</span><h2>Monitored cities</h2><p>City names present in processed observations</p></div><MapPin size={20}/></div>
          {cities.length ? <div className="city-chip-grid">{cities.map((name) => <button type="button" className={`city-chip ${city === name ? 'selected' : ''}`} key={name} onClick={() => setCity(city === name ? '' : name)}><MapPin size={13}/>{name}<ArrowUpRight size={12}/></button>)}</div> : <div className="chart-empty">No city names returned yet.</div>}
          <p className="city-filter-note">{city ? `Latest observations filtered to ${city}.` : 'Select a city to filter the latest observations below.'}</p>
        </aside>
      </section>

      <section className="panel latest-panel">
        <div className="panel-heading latest-heading">
          <div><h2>Latest stored observations</h2><p>{latestTotal.toLocaleString()} matching observations reported by the API</p></div>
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
        {latestError ? (
          <div className="table-empty" role="alert">Could not load latest observations: {latestError}</div>
        ) : latest.length === 0 ? (
          <div className="table-empty">No processed observations match these filters.</div>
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
