import { useEffect, useMemo, useState } from 'react'
import { Activity, MapPin, RefreshCw, Wind } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import MetricCard from '../components/MetricCard'
import StatusPill from '../components/StatusPill'
import { api } from '../api/client'
import { useLiveUpdates } from '../contexts/LiveUpdatesContext'
import type { ApiRecord } from '../api/client'

type CitySummary = { name: string; records: number; latest: ApiRecord | null; error?: string }
const CITY_REFRESH_INTERVAL_MS = 5_000
const STALE_AFTER_MS = 10 * 60_000
const POLLUTANTS = [
  { value: 'pm25', label: 'PM2.5' },
  { value: 'pm10', label: 'PM10' },
  { value: 'no2', label: 'NO₂' },
  { value: 'o3', label: 'O₃' },
  { value: 'co', label: 'CO' },
  { value: 'so2', label: 'SO₂' },
]

function readable(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'number') return Number.isFinite(value) ? value.toLocaleString() : '—'
  if (typeof value === 'string' || typeof value === 'boolean') return String(value)
  return '—'
}

function latestReading(record: ApiRecord | null): string {
  if (!record) return 'No latest reading'
  const pollutant = readable(record.pollutant)
  const unit = typeof record.unit === 'string' ? ` ${record.unit}` : ''
  return `${pollutant.toUpperCase()} · ${readable(record.value)}${unit}`
}

function storedTime(record: ApiRecord | null): Date | null {
  const value = record?.stored_at_utc || record?.ingested_at_utc
  if (!value) return null
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

function freshness(record: ApiRecord | null): { state: 'fresh' | 'stale' | 'unknown'; label: string } {
  const date = storedTime(record)
  if (!date) return { state: 'unknown', label: 'Receive time unavailable' }
  const ageMs = Date.now() - date.getTime()
  const age = ageMs < 60_000 ? 'under 1 min ago' : `${Math.floor(ageMs / 60_000)} min ago`
  return ageMs > STALE_AFTER_MS
    ? { state: 'stale', label: `Stale · received ${age}` }
    : { state: 'fresh', label: `Received ${age}` }
}

function timeOf(record: ApiRecord | null): string {
  if (!record) return 'No timestamp available'
  const value = record.event_time || record.timestamp
  if (typeof value !== 'string') return 'No timestamp available'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}

export default function CityMonitoringPage() {
  const { revision } = useLiveUpdates()
  const [cities, setCities] = useState<CitySummary[]>([])
  const [selectedCity, setSelectedCity] = useState('')
  const [pollutant, setPollutant] = useState('pm25')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [refreshKey, setRefreshKey] = useState(0)
  const [checkedAt, setCheckedAt] = useState<Date | null>(null)

  useEffect(() => {
    let active = true
    let controller: AbortController | undefined
    let timer: number | undefined

    const loadCities = async () => {
      controller = new AbortController()
      try {
        const result = await api.cities(controller.signal)
        const names = (result.items || []).map((item) => item.name).filter(Boolean)
        const summaries = await Promise.all(names.map(async (name): Promise<CitySummary> => {
          try {
            const response = await api.latest(name, pollutant, controller?.signal, 1, 'air-quality-processed')
            return { name, records: response.pagination?.total ?? 0, latest: response.items?.[0] ?? null }
          } catch (reason) {
            if (controller?.signal.aborted) return { name, records: 0, latest: null }
            return { name, records: 0, latest: null, error: reason instanceof Error ? reason.message : 'Request failed' }
          }
        }))
        if (!active) return
        setCities(summaries)
        setError(null)
        setSelectedCity((current) => names.includes(current) ? current : names[0] || '')
      } catch (reason: unknown) {
        if (!active || (reason instanceof DOMException && reason.name === 'AbortError')) return
        setError(reason instanceof Error ? reason.message : 'Unable to load city list')
      } finally {
        if (active) {
          setLoading(false)
          setCheckedAt(new Date())
          timer = window.setTimeout(() => { void loadCities() }, CITY_REFRESH_INTERVAL_MS)
        }
      }
    }

    setLoading(true)
    void loadCities()
    return () => {
      active = false
      if (timer !== undefined) window.clearTimeout(timer)
      controller?.abort()
    }
  }, [refreshKey, revision, pollutant])

  const selected = useMemo(() => cities.find((city) => city.name === selectedCity) || null, [cities, selectedCity])
  const pollutantLabel = POLLUTANTS.find((item) => item.value === pollutant)?.label || pollutant.toUpperCase()
  const chartData = useMemo(() => cities.flatMap((city) => {
    const rawValue = city.latest?.value
    if (rawValue === null || rawValue === undefined || rawValue === '') return []
    const value = Number(rawValue)
    if (!Number.isFinite(value) || !city.latest) return []
    return [{
      city: city.name,
      value,
      unit: typeof city.latest.unit === 'string' ? city.latest.unit : '',
    }]
  }), [cities])
  const chartUnits = new Set(chartData.map((item) => item.unit))
  const comparableUnits = chartUnits.size === 1 && Boolean(chartData[0]?.unit)

  return (
    <>
      <section className="page-heading">
        <div><div className="eyebrow">CITY-LEVEL OBSERVATIONS</div><h1>City monitoring</h1><p className="page-subtitle">Compare latest modelled pollutant values by city. API checked every 5 seconds; not ground-sensor measurements.</p></div>
        <div className="heading-meta"><StatusPill label={error ? 'City API unavailable' : loading ? 'Loading cities' : 'City API responded'} tone={error ? 'warning' : loading ? 'neutral' : 'good'} /><span>Module 16 · City Monitoring</span></div>
      </section>
      {error && <section className="notice-panel notice-error" role="alert"><div><strong>Could not load cities</strong><p>{error}. Confirm that the M12 FastAPI service is running.</p></div></section>}
      <section className="metric-grid" aria-label="City monitoring summary">
        <MetricCard label="Cities with observations" value={loading ? '…' : String(cities.length)} detail="Distinct city names returned by API" icon="⌖" />
        <MetricCard label="Cities plotted" value={String(chartData.length)} detail={`${pollutantLabel} readings with numeric values`} icon="◷" />
        <MetricCard label="Selected pollutant" value={pollutantLabel} detail="Choose a pollutant to compare cities" icon="◈" />
        <MetricCard label="Latest observation" value={selected?.latest ? 'Available' : '—'} detail={selected ? timeOf(selected.latest) : 'Select a city with records'} icon="◎" />
      </section>
      <section className="m16-city-layout">
        <div className="panel m16-city-list">
          <div className="panel-heading"><div><h2>Monitored cities</h2><p>{pollutantLabel} · last API check {checkedAt ? checkedAt.toLocaleTimeString() : 'pending'}</p></div><MapPin size={19} /></div>
          {loading ? <div className="table-empty">Loading cities…</div> : cities.length === 0 ? <div className="table-empty">No cities are currently available in stored records.</div> : (
            <div className="m16-city-cards">
              {cities.map((city) => {
                const status = freshness(city.latest)
                return (
                  <button type="button" key={city.name} className={`m16-city-card ${selectedCity === city.name ? 'selected' : ''}`} onClick={() => setSelectedCity(city.name)}>
                    <span className="m16-city-card-top"><strong>{city.name}</strong><MapPin size={15} /></span>
                    <span className="m16-city-reading">{latestReading(city.latest)}</span>
                    <span className={`m16-freshness ${status.state}`}>{status.label}</span>
                    <span className="m16-city-count">{city.records.toLocaleString()} {pollutantLabel} records</span>
                    <span className="m16-city-time">Observed {timeOf(city.latest)} · stored {storedTime(city.latest)?.toLocaleString() || 'time unavailable'}</span>
                  </button>
                )
              })}
            </div>
          )}
        </div>
        <div className="panel m16-city-detail">
          <div className="panel-heading m16-chart-heading">
            <div><h2>Latest {pollutantLabel} by city</h2><p>API values · checked every 5 seconds · last check {checkedAt ? checkedAt.toLocaleTimeString() : 'pending'}</p></div>
            <Activity size={19} />
          </div>
          <div className="m16-chart-toolbar">
            <label>Pollutant
              <select value={pollutant} onChange={(event) => {
                setCities([])
                setPollutant(event.target.value)
              }}>
                {POLLUTANTS.map((item) => <option value={item.value} key={item.value}>{item.label}</option>)}
              </select>
            </label>
            <button className="refresh-button" type="button" onClick={() => setRefreshKey((key) => key + 1)} disabled={loading}><RefreshCw size={14} /> Refresh</button>
          </div>
          {loading && chartData.length === 0 ? <div className="table-empty">Loading city readings…</div> : chartData.length === 0 ? <div className="table-empty">No numeric {pollutantLabel} readings are available. No values are generated for empty results.</div> : !comparableUnits ? <div className="table-empty">Cannot compare these city values because their units differ or were not provided.</div> : (
            <div className="m16-city-chart" role="img" aria-label={`Latest ${pollutantLabel} values for monitored cities`}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 12, bottom: 4, left: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="city" interval={0} angle={-20} textAnchor="end" height={55} tick={{ fontSize: 10 }} tickLine={false} axisLine={false} />
                  <YAxis unit={chartData[0]?.unit ? ` ${chartData[0].unit}` : ''} tickLine={false} axisLine={false} width={78} />
                  <Tooltip />
                  <Bar dataKey="value" name={pollutantLabel} radius={[5, 5, 0, 0]}>
                    {chartData.map((item) => <Cell key={item.city} fill={item.city === selectedCity ? '#168873' : '#53bda7'} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
          <p className="m16-note"><Wind size={13} /> Bars use the latest stored API record for each city. Select a city on the left to highlight it; missing readings are omitted, not invented.</p>
        </div>
      </section>
      <section className="m16-integrity-note"><strong>Refresh versus new measurements</strong><p>API refreshes every 5 seconds; collection is configured every 5 minutes. “Stale” means the record was stored over 10 minutes ago. New readings appear only after collection and storage; provider timestamps may update less often.</p></section>
      <footer className="page-footer">AirPulse Pakistan <span>·</span> M16 City Monitoring <span>·</span> Stored API records only</footer>
    </>
  )
}
