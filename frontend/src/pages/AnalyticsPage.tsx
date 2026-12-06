import { useEffect, useMemo, useState } from 'react'
import { BarChart3, Database, RefreshCw, Wind } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import StatusPill from '../components/StatusPill'
import { api } from '../api/client'
import { useLiveUpdates } from '../contexts/LiveUpdatesContext'
import type { ApiRecord, AnalyticsResponse } from '../api/client'
import { aggregateCityAverages } from '../utils/cityAverages'

const OBSERVATION_TOPIC = 'air-quality-processed'
const WINDOW_PAGE_SIZE = 100

function display(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') return String(value)
  return '—'
}

function formatTime(value: unknown): string {
  if (typeof value !== 'string' || !value) return '—'
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString()
}

export default function AnalyticsPage() {
  const { revision } = useLiveUpdates()
  const [data, setData] = useState<AnalyticsResponse | null>(null)
  const [observationRecords, setObservationRecords] = useState<ApiRecord[]>([])
  const [windowRecords, setWindowRecords] = useState<ApiRecord[]>([])
  const [windowTotal, setWindowTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [sampleLoading, setSampleLoading] = useState(true)
  const [windowsLoading, setWindowsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [sampleError, setSampleError] = useState<string | null>(null)
  const [windowsError, setWindowsError] = useState<string | null>(null)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setLoading(true)
    setSampleLoading(true)
    setWindowsLoading(true)
    setError(null)
    setSampleError(null)
    setWindowsError(null)

    api.analytics(controller.signal)
      .then((result) => { if (active) setData(result) })
      .catch((reason: unknown) => {
        if (!active || (reason instanceof DOMException && reason.name === 'AbortError')) return
        setError(reason instanceof Error ? reason.message : 'Unable to load pollutant counts')
      })
      .finally(() => { if (active) setLoading(false) })

    api.latest('', '', controller.signal, 500, OBSERVATION_TOPIC)
      .then((result) => { if (active) setObservationRecords(result.items || []) })
      .catch((reason: unknown) => {
        if (!active || (reason instanceof DOMException && reason.name === 'AbortError')) return
        setSampleError(reason instanceof Error ? reason.message : 'Unable to load observation sample')
      })
      .finally(() => { if (active) setSampleLoading(false) })

    api.alerts(0, WINDOW_PAGE_SIZE, controller.signal)
      .then((result) => {
        if (!active) return
        setWindowRecords(result.items || [])
        setWindowTotal(result.pagination?.total ?? result.count ?? result.items?.length ?? 0)
      })
      .catch((reason: unknown) => {
        if (!active || (reason instanceof DOMException && reason.name === 'AbortError')) return
        setWindowsError(reason instanceof Error ? reason.message : 'Unable to load Spark window events')
      })
      .finally(() => { if (active) setWindowsLoading(false) })

    return () => {
      active = false
      controller.abort()
    }
  }, [refreshKey, revision])

  const rows = useMemo(() => Object.entries(data?.records_by_pollutant || {}).sort((a, b) => b[1] - a[1]), [data])
  const maxCount = Math.max(1, ...rows.map(([, count]) => count))
  const averages = useMemo(() => aggregateCityAverages(observationRecords), [observationRecords])
  const rankedAverages = useMemo(() => {
    const groupRanks = new Map<string, number>()
    return averages.map((item) => {
      const rank = (groupRanks.get(item.groupKey) || 0) + 1
      groupRanks.set(item.groupKey, rank)
      return { ...item, rank }
    })
  }, [averages])
  const rankedCityGroups = useMemo(() => new Set(averages.map((item) => item.groupKey)).size, [averages])

  return (
    <>
      <section className="page-heading">
        <div><div className="eyebrow">STORED-RECORD ANALYSIS</div><h1>Air quality analytics</h1><p className="page-subtitle">Compare bounded observation samples and inspect persisted Spark event-time window results.</p></div>
        <div className="heading-meta"><StatusPill label={error || sampleError || windowsError ? 'Some analytics unavailable' : loading || sampleLoading || windowsLoading ? 'Loading analytics' : 'Analytics updated'} tone={error || sampleError || windowsError ? 'warning' : loading || sampleLoading || windowsLoading ? 'neutral' : 'good'} /><span>Module 16 · Analytics</span></div>
      </section>

      {error && <section className="notice-panel notice-error" role="alert"><div className="notice-icon"><Database size={19} /></div><div><strong>Pollutant counts unavailable</strong><p>{error}. Confirm that the M12 FastAPI backend is running.</p></div></section>}
      {data?.note && <section className="notice-panel"><div className="notice-icon"><Database size={19} /></div><div><strong>How to read these results</strong><p>{data.note}</p></div></section>}

      <section className="metric-grid" aria-label="Analytics summary">
        <MetricCard label="Records sampled" value={loading ? '…' : (data?.records_sampled ?? 0).toLocaleString()} detail="Up to 500 processed observations" icon="◷" />
        <MetricCard label="Pollutant categories" value={loading ? '…' : String(rows.length)} detail="Distinct labels in the sample" icon="◈" />
        <MetricCard label="Comparable categories" value={sampleLoading ? '…' : String(rankedCityGroups)} detail="Separated by pollutant, unit and source" icon="⌖" />
        <MetricCard label="Persisted M10 windows" value={windowsLoading ? '…' : windowTotal.toLocaleString()} detail="Threshold-qualified events in alerts topic" icon="▤" />
      </section>

      <section className="panel m16-analytics-panel">
        <div className="panel-heading"><div><h2>Records by pollutant</h2><p>Counts from up to 500 processed observations; these are not concentrations.</p></div><BarChart3 size={20} /></div>
        {loading ? <div className="table-empty">Loading pollutant counts…</div> : rows.length === 0 ? <div className="table-empty">No pollutant-grouped records were returned. The chart will populate when stored observations are available.</div> : (
          <div className="m16-bars" role="img" aria-label="Horizontal bar chart of stored record counts by pollutant">
            {rows.map(([name, count]) => <div className="m16-bar-row" key={name}><div className="m16-bar-label"><strong>{name}</strong><span>{count.toLocaleString()} records</span></div><div className="m16-bar-track"><div className="m16-bar-fill" style={{ width: `${(count / maxCount) * 100}%` }} /></div></div>)}
          </div>
        )}
        <div className="m16-analytics-foot"><span>Sample size: {loading ? '—' : (data?.records_sampled ?? 0).toLocaleString()}</span><button className="refresh-button" type="button" onClick={() => setRefreshKey((key) => key + 1)} disabled={loading || sampleLoading || windowsLoading}><RefreshCw size={14} /> Refresh analytics</button></div>
      </section>

      <section className="panel m16-analytics-panel">
        <div className="panel-heading"><div><h2>City average and ranking</h2><p>Mean value per city within each pollutant, unit, provider and data type group.</p></div><Wind size={20} /></div>
        <div className="m16-integrity-note"><strong>Sample comparison, not full history</strong><p>Based on the latest {observationRecords.length} processed records returned by the API (maximum 500). Rankings restart within each comparable group; different pollutants, units or sources are never ranked against one another. This is API-side sample analysis, not a Spark-computed result.</p></div>
        {sampleError && <div className="table-empty m16-error" role="alert">Could not load city comparisons: {sampleError}</div>}
        {sampleLoading ? <div className="table-empty">Loading processed observation sample…</div> : rankedAverages.length === 0 ? <div className="table-empty">No valid city values were returned for comparison.</div> : (
          <div className="table-scroll">
            <table className="observations-table">
              <thead><tr><th>Rank</th><th>Comparison group</th><th>City</th><th>Mean</th><th>Records</th></tr></thead>
              <tbody>
                {rankedAverages.map((item) => (
                  <tr key={item.key}>
                    <td>#{item.rank}</td>
                    <td>{item.groupLabel}</td>
                    <td>{item.city}</td>
                    <td>{item.average.toFixed(2)} {item.unit}</td>
                    <td>{item.observations}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="panel m16-analytics-panel">
        <div className="panel-heading"><div><h2>Spark event-time window results</h2><p>M10 window averages persisted as threshold-exceeded events to <code>air-quality-alerts</code>.</p></div><BarChart3 size={20} /></div>
        <div className="m16-integrity-note"><strong>Actual Spark output, intentionally scoped</strong><p>M10 groups by event-time window, city, pollutant, unit, provider and data type. The current pipeline persists only windows that cross an explicitly configured threshold, not every computed window.</p></div>
        {windowsError && <div className="table-empty m16-error" role="alert">Could not load persisted Spark windows: {windowsError}</div>}
        {windowsLoading ? <div className="table-empty">Loading persisted M10 window events…</div> : windowRecords.length === 0 ? <div className="table-empty">No threshold-qualified M10 window events are persisted yet. Check the M10 threshold configuration and alerts topic.</div> : (
          <div className="table-scroll">
            <table className="observations-table">
              <thead><tr><th>City / pollutant</th><th>Window (event time)</th><th>Average</th><th>Maximum</th><th>Records</th><th>Threshold</th><th>Source</th></tr></thead>
              <tbody>
                {windowRecords.map((record, index) => {
                  const key = String(record.record_id ?? record.alert_id ?? index)
                  return (
                    <tr key={key}>
                      <td>{display(record.city)} / {display(record.pollutant)}</td>
                      <td>{formatTime(record.window_start)} – {formatTime(record.window_end)}</td>
                      <td>{display(record.average_value)} {display(record.unit)}</td>
                      <td>{display(record.maximum_value)} {display(record.unit)}</td>
                      <td>{display(record.record_count)}</td>
                      <td>{display(record.configured_threshold)} {display(record.unit)}</td>
                      <td>{display(record.provider)}<div className="m18-window">{display(record.data_type)}</div></td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
        <div className="m16-analytics-foot"><span>Showing {windowsLoading ? '—' : windowRecords.length} of {windowsLoading ? '—' : windowTotal} persisted events (latest {WINDOW_PAGE_SIZE} maximum)</span></div>
      </section>

      <section className="m16-integrity-note"><strong>Data integrity note</strong><p>Pollutant counts and city averages use bounded persisted-record samples. Spark rows are persisted M10 event-time window events and include only configured threshold exceedances. AQI, health impact, forecasts and full-history trends are not inferred.</p></section>
      <footer className="page-footer">AirPulse Pakistan <span>·</span> M16 Air Quality Analytics</footer>
    </>
  )
}
