import { useEffect, useMemo, useState } from 'react'
import {
  Activity, ArrowUpRight, CircleHelp, Clock3, Database, FlaskConical,
  Layers3, MapPin, Radio, RefreshCw, TrendingUp, Wind,
} from 'lucide-react'
import {
  ResponsiveContainer, PieChart, Pie, Cell, Tooltip, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, LineChart, Line, Legend,
} from 'recharts'
import StatusPill from '../components/StatusPill'
import MapPanel from '../components/MapPanel'
import { api, getApiBase } from '../api/client'
import { useLiveUpdates } from '../contexts/LiveUpdatesContext'
import type { ApiRecord, HealthResponse, MapPoint, OverviewResponse, SystemResponse } from '../api/client'
import { aggregateCityAverages, type CityAverage } from '../utils/cityAverages'

type TrendRow = Record<string, string | number | null> & {
  dateKey: string
  dateLabel: string
}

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

function observationAge(value?: string | null): string {
  if (!value) return 'Age unavailable'
  const timestamp = Date.parse(value)
  if (!Number.isFinite(timestamp)) return 'Age unavailable'

  const elapsedMinutes = Math.floor((Date.now() - timestamp) / 60_000)
  if (elapsedMinutes < 0) return 'Timestamp is in the future'
  if (elapsedMinutes < 1) return 'Less than one minute ago'
  if (elapsedMinutes < 60) return `${elapsedMinutes} min ago`

  const elapsedHours = Math.floor(elapsedMinutes / 60)
  if (elapsedHours < 24) return `${elapsedHours} hr ago`
  const elapsedDays = Math.floor(elapsedHours / 24)
  return `${elapsedDays} day${elapsedDays === 1 ? '' : 's'} ago`
}

function recordGroupKey(record: ApiRecord): string {
  const text = (value: unknown, fallback: string) =>
    typeof value === 'string' && value.trim() ? value.trim() : fallback

  return JSON.stringify([
    text(record.pollutant, '').toUpperCase(),
    text(record.unit, 'unit not provided'),
    text(record.data_type, 'unknown').toUpperCase(),
    text(record.provider, 'unknown'),
  ])
}

function numericValue(value: unknown): number | null {
  if (typeof value !== 'number' && typeof value !== 'string') return null
  if (typeof value === 'string' && !value.trim()) return null
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

function aggregateDailyCityTrend(records: ApiRecord[], groupKey: string): { rows: TrendRow[]; cities: string[] } {
  const days = new Map<string, Map<string, { total: number; count: number }>>()
  const cityNames = new Set<string>()

  records.forEach((record) => {
    if (recordGroupKey(record) !== groupKey) return

    const city = typeof record.city === 'string' ? record.city.trim() : ''
    const value = numericValue(record.value)
    const timestamp = record.event_time || record.timestamp
    if (!city || value === null || typeof timestamp !== 'string') return

    const parsedTime = new Date(timestamp)
    if (Number.isNaN(parsedTime.getTime())) return

    const dateKey = parsedTime.toISOString().slice(0, 10)
    const cityValues = days.get(dateKey) || new Map<string, { total: number; count: number }>()
    const current = cityValues.get(city) || { total: 0, count: 0 }
    current.total += value
    current.count += 1
    cityValues.set(city, current)
    days.set(dateKey, cityValues)
    cityNames.add(city)
  })

  const rows = [...days.entries()]
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([dateKey, cityValues]) => {
      const dateLabel = new Date(`${dateKey}T00:00:00Z`).toLocaleDateString(undefined, {
        month: 'short',
        day: 'numeric',
        timeZone: 'UTC',
      })
      const row: TrendRow = { dateKey, dateLabel }
      cityValues.forEach(({ total, count }, city) => { row[city] = total / count })
      return row
    })

  return { rows, cities: [...cityNames].sort((left, right) => left.localeCompare(right)) }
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
  const [trendRecords, setTrendRecords] = useState<ApiRecord[]>([])
  const [trendLoading, setTrendLoading] = useState(true)
  const [pieLoading, setPieLoading] = useState(true)
  const [trendError, setTrendError] = useState<string | null>(null)
  const [pieError, setPieError] = useState<string | null>(null)
  const [latestTotal, setLatestTotal] = useState(0)
  const [latestError, setLatestError] = useState<string | null>(null)
  const [city, setCity] = useState('')
  const [pollutant, setPollutant] = useState('')
  const [trendPollutant, setTrendPollutant] = useState('pm25')
  const [comparisonGroupKey, setComparisonGroupKey] = useState('')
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
    setTrendLoading(true)
    setTrendError(null)

    api.latest('', trendPollutant, controller.signal, 500, 'air-quality-processed')
      .then((result) => {
        if (active) setTrendRecords(result.items || [])
      })
      .catch((error: unknown) => {
        if (!active || (error instanceof DOMException && error.name === 'AbortError')) return
        setTrendRecords([])
        setTrendError(error instanceof Error ? error.message : `Unable to load ${trendPollutant.toUpperCase()} sample`)
      })
      .finally(() => {
        if (active) setTrendLoading(false)
      })

    return () => {
      active = false
      controller.abort()
    }
  }, [refreshKey, revision, trendPollutant])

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
  const trendPollutants = useMemo(
    () => pollutants.length ? pollutants : ['pm25'],
    [pollutants],
  )
  useEffect(() => {
    if (!pollutants.length) return
    const availablePollutant = pollutants.find((name) => name.toLowerCase() === trendPollutant.toLowerCase())
      || pollutants[0]
    if (availablePollutant !== trendPollutant) setTrendPollutant(availablePollutant)
  }, [pollutants, trendPollutant])
  const validMapPoints = useMemo(
    () => mapPoints.filter((point) =>
      Number.isFinite(point.latitude) &&
      Number.isFinite(point.longitude) &&
      point.latitude >= -90 && point.latitude <= 90 &&
      point.longitude >= -180 && point.longitude <= 180
    ),
    [mapPoints],
  )
  const filteredMapPoints = useMemo(
    () => city ? validMapPoints.filter((point) => point.city === city) : validMapPoints,
    [validMapPoints, city],
  )
  const pollutantSample = useMemo(() => {
    const counts = new Map<string, number>()
    pieRecords.forEach((record) => {
      const name = typeof record.pollutant === 'string' ? record.pollutant.toUpperCase() : 'UNKNOWN'
      counts.set(name, (counts.get(name) || 0) + 1)
    })
    return [...counts.entries()].sort((a, b) => b[1] - a[1])
  }, [pieRecords])
  const cityAverages = useMemo(() => aggregateCityAverages(trendRecords), [trendRecords])
  const comparisonGroups = useMemo(() => {
    const groups = new Map<string, CityAverage>()
    cityAverages.forEach((average) => {
      if (!groups.has(average.groupKey)) groups.set(average.groupKey, average)
    })
    return [...groups.values()]
  }, [cityAverages])
  const selectedComparisonGroup = comparisonGroups.find((group) => group.groupKey === comparisonGroupKey)
    || comparisonGroups[0]
  const selectedGroupKey = selectedComparisonGroup?.groupKey || ''
  const comparableCityAverages = cityAverages
    .filter((average) => average.groupKey === selectedGroupKey)
    .sort((left, right) => right.average - left.average)
  const dailyTrend = useMemo(
    () => aggregateDailyCityTrend(trendRecords, selectedGroupKey),
    [trendRecords, selectedGroupKey],
  )

  const chartColors = ['#13a58b', '#438bd0', '#9b78cf', '#e5a34c', '#45aab2', '#d87587']

  return (
    <>
      <section className="page-heading overview-heading">
        <div>
          <div className="eyebrow">AIRPULSE / NATIONAL MONITOR</div>
          <h1>Pakistan air quality overview</h1>
          <p className="page-subtitle">Understand what is stored, where observations are available, and whether the data service is responding.</p>
        </div>
        <div className="heading-meta overview-heading-meta">
          <div className="overview-api-status">
            <StatusPill label={health?.status === 'ok' ? 'API connected' : health ? 'Database degraded' : 'API not verified'} tone={health?.status === 'ok' ? 'good' : 'warning'} />
            <span>{lastUpdated ? `Page refreshed ${lastUpdated.toLocaleTimeString()}` : 'Waiting for API response'}</span>
          </div>
          <section className="overview-freshness-card" aria-label="Data freshness">
            <div className="overview-freshness-title"><Clock3 size={15} /><span>DATA FRESHNESS</span></div>
            <div className="overview-freshness-observation">
              <span>Latest source observation</span>
              <strong>{formattedTime(overview?.latest_observation_at_utc)}</strong>
              <small>Observation age · {observationAge(overview?.latest_observation_at_utc)}</small>
            </div>
            <div className="overview-freshness-times">
              <span><small>Fetched</small><strong>{formattedTime(overview?.latest_fetched_at_utc)}</strong></span>
              <span><small>Persisted</small><strong>{formattedTime(overview?.latest_persisted_at_utc)}</strong></span>
            </div>
            <div className="overview-freshness-source">
              {overview?.latest_provider || overview?.data_source || 'Source not reported'}
              {overview?.latest_data_type ? ` · ${overview.latest_data_type}` : ''}
            </div>
          </section>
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
        <button className="refresh-button overview-refresh" onClick={() => setRefreshKey((key) => key + 1)} disabled={loading || mapLoading || trendLoading || pieLoading} type="button"><RefreshCw size={14}/> Refresh overview</button>
      </section>

      <section className="overview-kpi-grid" aria-label="National air quality metrics">
        {[
          { label: 'Monitored cities', value: loading ? '—' : displayValue(cities.length), detail: 'Distinct cities in stored observations', Icon: MapPin },
          { label: 'Stored observations', value: loading ? '—' : displayValue(overview?.record_count), detail: 'Records currently reported by the API', Icon: Database },
          { label: 'Pollutant types', value: loading ? '—' : displayValue(pollutants.length), detail: 'Distinct pollutant labels returned', Icon: FlaskConical },
          { label: 'Mapped records', value: mapLoading ? '—' : displayValue(validMapPoints.length), detail: 'Records with valid API-provided coordinates', Icon: Layers3 },
        ].map(({ label, value, detail, Icon }) => (
          <article className="overview-kpi-card" key={label}>
            <div className="overview-kpi-heading">
              <span>{label}</span>
              <span className="overview-kpi-icon"><Icon size={18} aria-hidden="true" /></span>
            </div>
            <strong className="overview-kpi-value">{value}</strong>
            <span className="overview-kpi-detail">{detail}</span>
          </article>
        ))}
      </section>

      <section className="panel overview-trend-panel" aria-labelledby="overview-trend-title">
        <div className="overview-trend-heading">
          <div className="overview-trend-title">
            <span className="overview-trend-icon"><TrendingUp size={19} aria-hidden="true" /></span>
            <div>
              <span className="section-kicker">OBSERVATION HISTORY</span>
              <h2 id="overview-trend-title">Daily pollutant trend</h2>
              <p>Daily means from the latest processed observations returned by the API.</p>
              {selectedComparisonGroup && (
                <span className="overview-trend-group">{selectedComparisonGroup.groupLabel}</span>
              )}
            </div>
          </div>
          <div className="overview-chart-controls">
            <label>
              Pollutant
              <select value={trendPollutant} onChange={(event) => setTrendPollutant(event.target.value)}>
                {trendPollutants.map((name) => <option value={name} key={name}>{name.toUpperCase()}</option>)}
              </select>
            </label>
            {comparisonGroups.length > 1 && (
              <label>
                Comparable source group
                <select
                  aria-label="Comparable source group"
                  value={selectedGroupKey}
                  onChange={(event) => setComparisonGroupKey(event.target.value)}
                >
                  {comparisonGroups.map((group) => (
                    <option value={group.groupKey} key={group.groupKey}>{group.groupLabel}</option>
                  ))}
                </select>
              </label>
            )}
          </div>
        </div>

        {trendLoading ? (
          <div className="overview-chart-state" role="status">Loading {trendPollutant.toUpperCase()} observations…</div>
        ) : trendError ? (
          <div className="overview-chart-state is-error" role="alert">Could not load {trendPollutant.toUpperCase()} observations: {trendError}</div>
        ) : dailyTrend.rows.length === 0 ? (
          <div className="overview-chart-state">No dated {trendPollutant.toUpperCase()} observations are available in this sample.</div>
        ) : (
          <div className="overview-trend-chart">
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={dailyTrend.rows} margin={{ top: 10, right: 18, left: 0, bottom: 4 }}>
                <CartesianGrid vertical={false} stroke="var(--color-border)" strokeDasharray="3 5" />
                <XAxis dataKey="dateLabel" minTickGap={24} tick={{ fontSize: 10, fill: 'var(--color-text-muted)' }} tickLine={false} axisLine={{ stroke: 'var(--color-border)' }} />
                <YAxis width={48} tick={{ fontSize: 10, fill: 'var(--color-text-muted)' }} tickLine={false} axisLine={false} />
                <Tooltip
                  labelFormatter={(_label, items) => items[0]?.payload?.dateKey ?? String(_label)}
                  formatter={(value, name) => [`${Number(value).toFixed(2)} ${selectedComparisonGroup?.unit || ''}`, String(name)]}
                  contentStyle={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)', borderRadius: 10, color: 'var(--color-text)' }}
                />
                <Legend verticalAlign="bottom" height={28} wrapperStyle={{ fontSize: 10, color: 'var(--color-text-muted)' }} />
                {dailyTrend.cities.map((name, index) => (
                  <Line
                    key={name}
                    type="monotone"
                    dataKey={name}
                    name={name}
                    stroke={chartColors[index % chartColors.length]}
                    strokeWidth={2.2}
                    dot={{ r: 2, strokeWidth: 0 }}
                    activeDot={{ r: 4 }}
                    connectNulls={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
        <div className="chart-footnote">
          <CircleHelp size={13} />
          {`Sample: ${trendRecords.length} latest ${trendPollutant.toUpperCase()} records. Dates are grouped in UTC; daily means are kept separate by city, provider, data type and unit.`}
        </div>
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
              <div className="mini-chart-title">City comparison</div>
              {trendLoading ? (
                <div className="chart-empty">Loading {trendPollutant.toUpperCase()} comparison…</div>
              ) : trendError ? (
                <div className="chart-empty">Could not load comparison: {trendError}</div>
              ) : comparableCityAverages.length === 0 ? (
                <div className="chart-empty">No comparable city values are available.</div>
              ) : (
                <ResponsiveContainer width="100%" height={210}>
                  <BarChart
                    layout="vertical"
                    data={comparableCityAverages}
                    margin={{ top: 2, right: 14, left: 4, bottom: 2 }}
                  >
                    <CartesianGrid strokeDasharray="3 4" horizontal={false} stroke="var(--color-border)" />
                    <XAxis type="number" domain={[0, 'auto']} tick={{ fontSize: 9, fill: 'var(--color-text-muted)' }} tickLine={false} axisLine={{ stroke: 'var(--color-border)' }} />
                    <YAxis type="category" dataKey="city" width={80} tick={{ fontSize: 9, fill: 'var(--color-text-muted)' }} tickLine={false} axisLine={false} />
                    <Tooltip
                      formatter={(value, _name, item) => {
                        const payload = item?.payload
                        const observations = typeof payload?.observations === 'number' ? payload.observations : 0
                        return [`${Number(value).toFixed(2)} ${selectedComparisonGroup?.unit || ''} · n=${observations}`, 'Sample mean']
                      }}
                      contentStyle={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)', borderRadius: 10, color: 'var(--color-text)' }}
                    />
                    <Bar dataKey="average" name={`Mean ${trendPollutant.toUpperCase()}`} fill="var(--color-accent)" radius={[0, 5, 5, 0]} maxBarSize={18} />
                  </BarChart>
                </ResponsiveContainer>
              )}
              <div className="chart-footnote">
                <CircleHelp size={13} />
                {`Means use ${comparableCityAverages.reduce((total, item) => total + item.observations, 0)} sampled records. Only cities with the same provider, data type and unit are compared.`}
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
