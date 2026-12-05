import { useEffect, useMemo, useState } from 'react'
import { Activity, BarChart3, Clock3, Cpu, RefreshCw, Radio, Server } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import StatusPill from '../components/StatusPill'
import { observabilityApi, type BenchmarkRun, type SparkTelemetryItem } from '../api/observability'

function number(value: unknown, digits = 3): string {
  return typeof value === 'number' && Number.isFinite(value) ? value.toLocaleString(undefined, { maximumFractionDigits: digits }) : 'N/A'
}
function timestamp(value?: string): string {
  if (!value) return 'Timestamp unavailable'
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString()
}
function Metric({ label, value, detail }: { label: string; value: string; detail: string }) {
  return <div className="m20-live-metric"><span>{label}</span><strong>{value}</strong><small>{detail}</small></div>
}
function SparkJobCard({ item }: { item: SparkTelemetryItem }) {
  const ui = item.ui
  const stream = item.streaming
  const state = ui.available ? (ui.active ? 'Live' : 'UI reachable') : 'Unavailable'
  return <article className="m20-spark-job">
    <div className="m20-spark-job-head"><div><h3>{item.name}</h3><small>Local Spark UI · port {item.port}</small></div><StatusPill label={state} tone={ui.available && ui.active ? 'good' : 'warning'} /></div>
    {ui.application?.name && <p className="m20-spark-app">{ui.application.name} · {ui.application.id}</p>}
    <div className="m20-spark-metrics">
      <Metric label="Jobs" value={ui.jobs ? `${number(ui.jobs.total, 0)} total` : 'N/A'} detail={ui.jobs ? `${ui.jobs.running} running · ${ui.jobs.succeeded} succeeded · ${ui.jobs.failed} failed` : (ui.note || 'No Spark UI data')} />
      <Metric label="Stages" value={ui.stages ? `${number(ui.stages.total, 0)} total` : 'N/A'} detail={ui.stages ? `${ui.stages.active} active · ${ui.stages.complete} complete · ${ui.stages.failed} failed` : 'Not reported'} />
      <Metric label="Tasks" value={ui.tasks ? `${number(ui.tasks.total, 0)} total` : 'N/A'} detail={ui.tasks ? `${ui.tasks.completed} completed · ${ui.tasks.active} active` : 'Not reported'} />
      <Metric label="Micro-batch" value={stream.available ? `#${number(stream.batch_id, 0)}` : 'N/A'} detail={stream.available ? `${number(stream.num_input_rows, 0)} input rows · ${timestamp(stream.timestamp)}` : (stream.note || 'No progress snapshot')} />
      <Metric label="Input rate" value={stream.available ? number(stream.input_rows_per_second, 2) : 'N/A'} detail="Rows per second · Spark query progress" />
      <Metric label="Processed rate" value={stream.available ? number(stream.processed_rows_per_second, 2) : 'N/A'} detail="Rows per second · Spark query progress" />
      <Metric label="Batch duration" value={stream.available ? `${number(stream.trigger_execution_ms, 0)} ms` : 'N/A'} detail={stream.available ? `addBatch ${number(stream.add_batch_ms, 0)} ms` : 'Not reported'} />
      <Metric label="Query state" value={item.query_status || 'unknown'} detail={ui.executors != null ? `${ui.executors} active executors reported` : 'Executor data unavailable'} />
    </div>
    {!ui.available && <p className="m20-spark-note">{ui.note}</p>}
  </article>
}

export default function PdcPerformancePage() {
  const [runs, setRuns] = useState<BenchmarkRun[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [refreshedAt, setRefreshedAt] = useState<string | null>(null)
  const [telemetry, setTelemetry] = useState<SparkTelemetryItem[]>([])
  const [telemetryAt, setTelemetryAt] = useState<string | null>(null)
  const [telemetryError, setTelemetryError] = useState<string | null>(null)

  async function load(signal?: AbortSignal) {
    setLoading(true); setError(null)
    try {
      const result = await observabilityApi.pdc(signal)
      setRuns(result.items || [])
      setRefreshedAt(new Date().toISOString())
    } catch (reason) {
      if (!signal?.aborted) setError(reason instanceof Error ? reason.message : 'Unable to load PDC benchmark artifacts.')
    } finally { if (!signal?.aborted) setLoading(false) }
  }
  async function loadTelemetry(signal?: AbortSignal) {
    try {
      const result = await observabilityApi.sparkTelemetry(signal)
      setTelemetry(result.items || [])
      setTelemetryAt(result.observed_at_utc || new Date().toISOString())
      setTelemetryError(null)
    } catch (reason) {
      if (!signal?.aborted) setTelemetryError(reason instanceof Error ? reason.message : 'Unable to load live Spark telemetry.')
    }
  }
  useEffect(() => {
    const controller = new AbortController()
    void load(controller.signal); void loadTelemetry(controller.signal)
    const timer = window.setInterval(() => void loadTelemetry(controller.signal), 5000)
    return () => { controller.abort(); window.clearInterval(timer) }
  }, [])

  const latest = runs[0]
  const partitions = latest?.spark_dataframe_partitions || []
  const maxSeconds = Math.max(0, ...partitions.map((item) => item.average_seconds || 0), latest?.sequential?.average_seconds || 0)
  const fastest = useMemo(() => partitions.reduce<(typeof partitions)[number] | null>((best, item) => !best || item.average_seconds < best.average_seconds ? item : best, null), [partitions])
  const activeApps = telemetry.filter((item) => item.ui.available && item.ui.active).length

  return <>
    <section className="page-heading"><div><div className="eyebrow">PARALLEL &amp; DISTRIBUTED COMPUTING</div><h1>PDC performance</h1><p className="page-subtitle">Measured Spark experiments and live telemetry from the running streaming applications.</p></div><div className="heading-meta"><StatusPill label={error ? 'PDC API issue' : loading ? 'Loading artifacts' : runs.length ? 'Measured artifacts loaded' : 'No artifacts found'} tone={error ? 'warning' : runs.length ? 'good' : 'neutral'} /><span>Module 20 · PDC Performance</span></div></section>
    {error && <section className="notice-panel notice-error" role="alert"><div><strong>Benchmark data could not be loaded</strong><p>{error}</p></div></section>}
    <section className="m20-toolbar"><div><strong>Artifact-backed metrics</strong><span>{refreshedAt ? `Last API refresh: ${timestamp(refreshedAt)}` : 'Waiting for API response'}</span></div><button className="refresh-button" type="button" onClick={() => { void load(); void loadTelemetry() }} disabled={loading}><RefreshCw size={14} /> Refresh</button></section>
    <section className="metric-grid" aria-label="PDC benchmark summary"><MetricCard label="Saved benchmark runs" value={loading ? '…' : runs.length.toLocaleString()} detail="Valid M19 summary artifacts" icon="▤" /><MetricCard label="Latest input rows" value={number(latest?.dataset?.rows, 0)} detail="Deterministic benchmark fixture" icon="▦" /><MetricCard label="Sequential baseline" value={latest ? `${number(latest.sequential?.average_seconds)} s` : 'N/A'} detail="Average measured Python time" icon="◷" /><MetricCard label="Fastest Spark partition" value={fastest ? `${number(fastest.average_seconds)} s` : 'N/A'} detail={fastest ? `${fastest.partitions} partitions · ${number(fastest.speedup_vs_sequential, 4)}× speedup` : 'No partition measurements'} icon="ϟ" /></section>
    <section className="panel m20-live-note">
      <div className="panel-heading"><div><h2>Live Spark telemetry</h2><p>Auto-refreshes every 5 seconds · Spark UI REST API + Structured Streaming query progress</p></div><Radio size={19} /></div>
      <div className="m20-live-summary"><span><Server size={15} /> {activeApps} / {telemetry.length || 3} Spark UIs reachable</span><span>Last snapshot: {timestamp(telemetryAt || undefined)}</span></div>
      {telemetryError && <p className="m20-spark-note" role="alert">Telemetry API error: {telemetryError}</p>}
      <div className="m20-spark-job-grid">{telemetry.map((item) => <SparkJobCard key={item.key} item={item} />)}</div>
      {!telemetry.length && !telemetryError && <p className="m20-muted">Waiting for the first telemetry response…</p>}
    </section>
    {!loading && !error && !latest && <section className="panel m20-empty"><BarChart3 size={26} /><h2>No benchmark artifacts available</h2><p>The API did not find valid <code>data/benchmarks/m19-*/summary.json</code> files. No chart values are generated.</p></section>}
    {latest && <>
      <section className="m20-provenance-note"><strong>Fixture-data notice</strong><p>{latest.data_classification || 'Benchmark fixture'} · These rows are synthetic test inputs for performance experiments, not real Pakistan air-quality observations. Spark master: {latest.methodology?.spark_master || latest.environment?.spark_master || 'N/A'}.</p></section>
      <section className="m20-chart-grid">
        <article className="panel m20-chart-panel"><div className="panel-heading"><div><h2>Execution time by partition count</h2><p>Average seconds · lower is faster</p></div><Clock3 size={19} /></div><div className="m20-bars"><div className="m20-bar-row"><span>Sequential Python</span><div className="m20-track"><i style={{ width: `${maxSeconds ? Math.max(1, (Number(latest.sequential?.average_seconds || 0) / maxSeconds) * 100) : 0}%` }} /></div><b>{number(latest.sequential?.average_seconds)} s</b></div>{partitions.map((item) => <div className="m20-bar-row" key={item.partitions}><span>Spark · {item.partitions} part.</span><div className="m20-track"><i style={{ width: `${maxSeconds ? Math.max(1, (item.average_seconds / maxSeconds) * 100) : 0}%` }} /></div><b>{number(item.average_seconds)} s</b></div>)}{!partitions.length && <p className="m20-muted">Partition measurements are not present in this artifact.</p>}</div></article>
        <article className="panel m20-chart-panel"><div className="panel-heading"><div><h2>Throughput by execution mode</h2><p>Rows per second · measured values</p></div><Activity size={19} /></div><div className="m20-bars">{latest.sequential && <div className="m20-bar-row"><span>Sequential Python</span><div className="m20-track"><i style={{ width: `${Math.max(1, ((latest.sequential.throughput_rows_per_second || 0) / Math.max(1, latest.sequential.throughput_rows_per_second || 0, ...partitions.map((item) => item.throughput_rows_per_second || 0))) * 100)}%` }} /></div><b>{number(latest.sequential.throughput_rows_per_second, 0)}</b></div>}{partitions.map((item) => { const peak = Math.max(1, latest.sequential?.throughput_rows_per_second || 0, ...partitions.map((entry) => entry.throughput_rows_per_second || 0)); return <div className="m20-bar-row" key={item.partitions}><span>Spark · {item.partitions} part.</span><div className="m20-track"><i style={{ width: `${Math.max(1, (item.throughput_rows_per_second / peak) * 100)}%` }} /></div><b>{number(item.throughput_rows_per_second, 0)}</b></div> })}</div><p className="m20-chart-foot">Speedup is calculated against the sequential baseline. A value below 1× means Spark took longer in this measured run.</p></article>
      </section>
      <section className="panel m20-table-panel"><div className="panel-heading"><div><h2>Partition benchmark details</h2><p>Raw values from the selected latest run: {latest.run_id}</p></div><Cpu size={19} /></div>{partitions.length ? <div className="table-scroll"><table className="observations-table"><thead><tr><th>Partitions</th><th>Avg. seconds</th><th>Rows/sec</th><th>Speedup</th><th>Efficiency</th><th>Output match</th></tr></thead><tbody>{partitions.map((item) => <tr key={item.partitions}><td>{item.partitions}</td><td>{number(item.average_seconds)}</td><td>{number(item.throughput_rows_per_second, 0)}</td><td>{number(item.speedup_vs_sequential, 4)}×</td><td>{typeof item.parallel_efficiency_two_local_workers === 'number' ? `${number(item.parallel_efficiency_two_local_workers * 100, 2)}%` : 'N/A'}</td><td>{item.output_matches_sequential === true ? 'Yes' : item.output_matches_sequential === false ? 'No' : 'N/A'}</td></tr>)}</tbody></table></div> : <p className="m20-muted">No partition-level results in this run.</p>}</section>
      <section className="panel m20-run-meta"><div className="panel-heading"><div><h2>Run provenance</h2><p>Environment and measurement context</p></div></div><div className="m20-meta-grid"><div><span>Run ID</span><strong>{latest.run_id}</strong></div><div><span>Created (UTC)</span><strong>{timestamp(latest.created_at_utc)}</strong></div><div><span>Trials</span><strong>{number(latest.methodology?.trials, 0)}</strong></div><div><span>PySpark</span><strong>{latest.environment?.pyspark || 'N/A'}</strong></div><div><span>Logical CPUs</span><strong>{number(latest.environment?.cpu_logical_count, 0)}</strong></div><div><span>Peak process RSS</span><strong>{latest.environment?.process_max_rss_mb_at_capture != null ? `${number(latest.environment.process_max_rss_mb_at_capture)} MB` : 'N/A'}</strong></div></div>{(latest.limitations || []).length > 0 && <div className="m20-limitations"><strong>Recorded limitations</strong><ul>{latest.limitations?.map((item) => <li key={item}>{item}</li>)}</ul></div>}</section>
    </>}
    <footer className="page-footer">AirPulse Pakistan <span>·</span> M20 PDC Performance <span>·</span> Measured artifacts + live process telemetry</footer>
  </>
}
