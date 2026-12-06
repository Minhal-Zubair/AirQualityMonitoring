import { useEffect, useMemo, useState } from 'react'
import { Activity, MapPin, RefreshCw, Wind } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import StatusPill from '../components/StatusPill'
import { api } from '../api/client'
import { useLiveUpdates } from '../contexts/LiveUpdatesContext'
import type { ApiRecord } from '../api/client'

type CitySummary = { name: string; records: number; latest: ApiRecord | null; error?: string }
const CITY_REFRESH_INTERVAL_MS = 5_000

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
  const [records, setRecords] = useState<ApiRecord[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [detailError, setDetailError] = useState<string | null>(null)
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
            const response = await api.cityLatest(name, controller?.signal)
            return { name, records: response.pagination?.total ?? 0, latest: response.items?.[0] ?? null }
          } catch (reason) {
            if (controller?.signal.aborted) return { name, records: 0, latest: null }
            return { name, records: 0, latest: null, error: reason instanceof Error ? reason.message : 'Request failed' }
          }
        }))
        if (!active) return
        setCities(summaries)
        setError(null)
        setSelectedCity((current) => current || names[0] || '')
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
  }, [refreshKey, revision])

  useEffect(() => {
    if (!selectedCity) { setRecords([]); setTotal(0); return }
    let active = true
    let controller: AbortController | undefined
    let timer: number | undefined

    const loadSelectedCity = async () => {
      controller = new AbortController()
      try {
        const result = await api.latest(selectedCity, '', controller.signal, 12, 'air-quality-processed')
        if (!active) return
        setRecords(result.items || [])
        setTotal(result.pagination?.total ?? result.items?.length ?? 0)
        setDetailError(null)
      } catch (reason: unknown) {
        if (!active || (reason instanceof DOMException && reason.name === 'AbortError')) return
        setRecords([]); setTotal(0)
        setDetailError(reason instanceof Error ? reason.message : 'Unable to load city observations')
      } finally {
        if (active) {
          setDetailLoading(false)
          timer = window.setTimeout(() => { void loadSelectedCity() }, CITY_REFRESH_INTERVAL_MS)
        }
      }
    }

    setDetailLoading(true)
    void loadSelectedCity()
    return () => {
      active = false
      if (timer !== undefined) window.clearTimeout(timer)
      controller?.abort()
    }
  }, [selectedCity, refreshKey, revision])

  const selected = useMemo(() => cities.find((city) => city.name === selectedCity) || null, [cities, selectedCity])
  const pollutantCount = useMemo(() => new Set(records.map((record) => record.pollutant).filter(Boolean)).size, [records])

  return (
    <>
      <section className="page-heading">
        <div><div className="eyebrow">CITY-LEVEL OBSERVATIONS</div><h1>City monitoring</h1><p className="page-subtitle">The API is checked every 5 seconds. Readings change when the collector stores new observations.</p></div>
        <div className="heading-meta"><StatusPill label={error ? 'City API unavailable' : loading ? 'Loading cities' : 'City API responded'} tone={error ? 'warning' : loading ? 'neutral' : 'good'} /><span>Module 16 · City Monitoring</span></div>
      </section>
      {error && <section className="notice-panel notice-error" role="alert"><div><strong>Could not load cities</strong><p>{error}. Confirm that the M12 FastAPI service is running.</p></div></section>}
      <section className="metric-grid" aria-label="City monitoring summary">
        <MetricCard label="Cities with observations" value={loading ? '…' : String(cities.length)} detail="Distinct city names returned by API" icon="⌖" />
        <MetricCard label="Selected city records" value={detailLoading ? '…' : total.toLocaleString()} detail="Total reported by latest endpoint" icon="◷" />
        <MetricCard label="Pollutants in latest sample" value={detailLoading ? '…' : String(pollutantCount)} detail="Distinct labels in displayed records" icon="◈" />
        <MetricCard label="Latest observation" value={selected?.latest ? 'Available' : '—'} detail={selected ? timeOf(selected.latest) : 'Select a city with records'} icon="◎" />
      </section>
      <section className="m16-city-layout">
        <div className="panel m16-city-list">
          <div className="panel-heading"><div><h2>Monitored cities</h2><p>Latest values · last API check {checkedAt ? checkedAt.toLocaleTimeString() : 'pending'}</p></div><MapPin size={19} /></div>
          {loading ? <div className="table-empty">Loading cities…</div> : cities.length === 0 ? <div className="table-empty">No cities are currently available in stored records.</div> : (
            <div className="m16-city-cards">
              {cities.map((city) => (
                <button type="button" key={city.name} className={`m16-city-card ${selectedCity === city.name ? 'selected' : ''}`} onClick={() => setSelectedCity(city.name)}>
                  <span className="m16-city-card-top"><strong>{city.name}</strong><MapPin size={15} /></span>
                  <span className="m16-city-reading">{latestReading(city.latest)}</span>
                  <span className="m16-city-count">{city.records.toLocaleString()} observations</span>
                  <span className="m16-city-time">{city.latest ? timeOf(city.latest) : city.error ? 'Summary unavailable' : 'No latest record'}</span>
                </button>
              ))}
            </div>
          )}
        </div>
        <div className="panel m16-city-detail">
          <div className="panel-heading"><div><h2>{selectedCity || 'City details'}</h2><p>Latest records returned by the M12 REST API</p></div><Activity size={19} /></div>
          {detailError && <div className="table-empty m16-error">{detailError}</div>}
          {detailLoading ? <div className="table-empty">Loading observations…</div> : records.length === 0 ? <div className="table-empty">No stored observations are available for this city. No values are generated for empty results.</div> : (
            <div className="table-scroll"><table className="observations-table"><thead><tr><th>Pollutant</th><th>Value</th><th>Recorded</th><th>Type</th></tr></thead><tbody>
              {records.map((record, index) => <tr key={record.record_id || `${record.pollutant}-${index}`}><td>{readable(record.pollutant)}</td><td>{readable(record.value)} {typeof record.unit === 'string' ? record.unit : ''}</td><td>{timeOf(record)}</td><td>{readable(record.data_type || record.source_type)}</td></tr>)}
            </tbody></table></div>
          )}
          <p className="m16-note"><Wind size={13} /> A blank data type means the API record did not provide that field; it is not inferred.</p>
          <button className="refresh-button" type="button" onClick={() => setRefreshKey((key) => key + 1)} disabled={loading || detailLoading}><RefreshCw size={14} /> Refresh city data</button>
        </div>
      </section>
      <section className="m16-integrity-note"><strong>Refresh versus new measurements</strong><p>The dashboard checks the API every 5 seconds, but the configured collector runs every 5 minutes. A displayed value only changes after a newer observation has been collected and stored; provider timestamps may update less often.</p></section>
      <footer className="page-footer">AirPulse Pakistan <span>·</span> M16 City Monitoring <span>·</span> Stored API records only</footer>
    </>
  )
}
