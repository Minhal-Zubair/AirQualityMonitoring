import { useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import {
  Activity, ArrowRight, BarChart3, CheckCircle2, Clock3, Cloud,
  Database, Filter, Gauge, Layers3, Network, Pause, Play, Radio,
  RefreshCw, Sparkles, Table2, Timer, Workflow, Zap,
} from 'lucide-react'
import {
  Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line,
  LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import StatusPill from '../components/StatusPill'
import {
  observabilityApi,
  type BenchmarkPartition,
  type BenchmarkRun,
  type SparkTelemetryItem,
  type SystemResponse,
} from '../api/observability'

type Tone = 'good' | 'warning' | 'neutral'
type ImplementationStatus = 'Implemented' | 'Partially Implemented' | 'Not Implemented'
type StageKey = 'source' | 'kafka' | 'streaming' | 'processing' | 'storage'
type RunSort = 'newest' | 'rows' | 'sequential' | 'speedup'

type RuntimeMetric = {
  batch: number | null
  rows: number | null
  inputRate: number | null
  processedRate: number | null
  durationMs: number | null
}

type RuntimeSample = {
  observedAt: number
  label: string
  values: Record<string, RuntimeMetric>
}

type ArchitectureStage = {
  key: StageKey
  title: string
  subtitle: string
  configured: string
  explanation: string
  icon: ReactNode
  status: { label: string; tone: Tone }
  activeQuery: boolean
  item?: SparkTelemetryItem
}

const RDD_BENCHMARK_PARTITIONS = 2
const RUNTIME_HISTORY_LIMIT = 36
const CODE_TRIGGER_INTERVAL_MS: Record<string, number> = {
  m8: 5000,
  m10: 10000,
  m11: 10000,
}

const CANONICAL_SCHEMA = [
  { field: 'record_id', type: 'STRING' },
  { field: 'data_type', type: 'STRING' },
  { field: 'provider', type: 'STRING' },
  { field: 'city', type: 'STRING' },
  { field: 'pollutant', type: 'STRING' },
  { field: 'value', type: 'DOUBLE' },
  { field: 'unit', type: 'STRING' },
  { field: 'observed_at_utc', type: 'STRING' },
  { field: 'event_time', type: 'TIMESTAMP · derived' },
]

const CONCEPTS: Array<{ index: string; title: string; status: ImplementationStatus }> = [
  { index: '01', title: 'RDD', status: 'Implemented' },
  { index: '02', title: 'DataFrame', status: 'Implemented' },
  { index: '03', title: 'Structured Streaming', status: 'Implemented' },
  { index: '04', title: 'Event-Time Windows', status: 'Implemented' },
  { index: '05', title: 'Watermarking', status: 'Implemented' },
  { index: '06', title: 'Caching & Persistence', status: 'Implemented' },
  { index: '07', title: 'Parallel Processing', status: 'Implemented' },
  { index: '08', title: 'Benchmarking', status: 'Implemented' },
]

const CONCEPT_VISUALS = [Layers3, Table2, Workflow, Clock3, Timer, Database, Network, BarChart3]

function finite(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

function number(value: unknown, digits = 3): string {
  const parsed = finite(value)
  return parsed === null ? 'N/A' : parsed.toLocaleString(undefined, { maximumFractionDigits: digits })
}

function timestamp(value?: string | null): string {
  if (!value) return 'Not reported'
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString()
}

function timeLabel(value: number): string {
  return new Date(value).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

function barWidth(value: number | null | undefined, maximum: number): string {
  if (typeof value !== 'number' || !Number.isFinite(value) || maximum <= 0) return '0%'
  return `${Math.min(100, Math.max(value > 0 ? 1 : 0, (value / maximum) * 100))}%`
}

function queryState(item?: SparkTelemetryItem): { label: string; tone: Tone } {
  if (!item) return { label: 'No telemetry', tone: 'neutral' }
  if (item.query_status?.toLowerCase() === 'active') {
    if (item.streaming.batch_fresh && !item.streaming.stale) {
      return { label: 'Active · fresh progress', tone: 'good' }
    }
    if (item.streaming.stale) return { label: 'Active · stale progress', tone: 'warning' }
    return { label: 'Query active · no fresh batch', tone: 'warning' }
  }
  if (item.ui.available && item.ui.active) return { label: 'Spark UI active', tone: 'good' }
  if (item.ui.available) return { label: 'UI reachable · query idle', tone: 'neutral' }
  if (item.streaming.stale) return { label: 'Telemetry stale', tone: 'warning' }
  if (!item.ui.available && !item.streaming.available) return { label: 'Unavailable', tone: 'warning' }
  return { label: 'Status not confirmed', tone: 'neutral' }
}

function queryIsActive(item?: SparkTelemetryItem): boolean {
  return item?.query_status?.toLowerCase() === 'active' || (item?.ui.available === true && item.ui.active === true)
}

function probeState(status?: string, error?: boolean): { label: string; tone: Tone } {
  if (status === 'available') return { label: 'Available', tone: 'good' }
  if (status === 'degraded') return { label: 'Degraded', tone: 'warning' }
  if (status === 'unavailable') return { label: 'Unavailable', tone: 'warning' }
  if (error) return { label: 'Probe failed', tone: 'warning' }
  return { label: status === 'unknown' ? 'Unknown' : 'Checking', tone: 'neutral' }
}

function findApp(items: SparkTelemetryItem[], key: string): SparkTelemetryItem | undefined {
  return items.find((item) => item.key.toLowerCase() === key)
    || items.find((item) => item.name.toLowerCase().includes(key))
}

function configuredTriggerMs(item?: SparkTelemetryItem): number | null {
  if (!item) return null
  const key = item.key.toLowerCase()
  const match = Object.keys(CODE_TRIGGER_INTERVAL_MS).find((candidate) => key.includes(candidate))
  return match ? CODE_TRIGGER_INTERVAL_MS[match] : null
}

function buildRuntimeSample(items: SparkTelemetryItem[], observedAtUtc?: string): RuntimeSample {
  const parsed = observedAtUtc ? Date.parse(observedAtUtc) : Number.NaN
  const observedAt = Number.isFinite(parsed) ? parsed : Date.now()
  const values: Record<string, RuntimeMetric> = {}

  items.forEach((item) => {
    const stream = item.streaming
    const fresh = stream.available && stream.batch_fresh === true && stream.stale !== true
    values[item.key] = {
      batch: fresh ? finite(stream.batch_id ?? stream.last_batch_id) : null,
      rows: fresh ? finite(stream.num_input_rows) : null,
      inputRate: fresh ? finite(stream.input_rows_per_second) : null,
      processedRate: fresh ? finite(stream.processed_rows_per_second) : null,
      durationMs: fresh ? finite(stream.trigger_execution_ms) : null,
    }
  })

  return { observedAt, label: timeLabel(observedAt), values }
}

function batchMetric(item?: SparkTelemetryItem): RuntimeMetric | undefined {
  if (!item) return undefined
  const stream = item.streaming
  const fresh = stream.available && stream.batch_fresh === true && stream.stale !== true
  return {
    batch: fresh ? finite(stream.batch_id ?? stream.last_batch_id) : null,
    rows: fresh ? finite(stream.num_input_rows) : null,
    inputRate: fresh ? finite(stream.input_rows_per_second) : null,
    processedRate: fresh ? finite(stream.processed_rows_per_second) : null,
    durationMs: fresh ? finite(stream.trigger_execution_ms) : null,
  }
}

function ImplementationStatusBadge({ status }: { status: ImplementationStatus }) {
  const modifier = status.toLowerCase().replace(/ /g, '-')
  return <span className={`pdc-lab-status pdc-lab-status--${modifier}`}>{status}</span>
}

function LabMetric({ label, value, detail }: { label: string; value: string; detail: string }) {
  return (
    <div className="pdc-lab-metric">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{detail}</small>
    </div>
  )
}

function ConceptCard({
  index,
  title,
  status,
  what,
  how,
  evidence,
  children,
}: {
  index: string
  title: string
  status: ImplementationStatus
  what: string
  how: string
  evidence: ReactNode
  children: ReactNode
}) {
  const [playing, setPlaying] = useState(true)
  const Visual = CONCEPT_VISUALS[Number(index) - 1] || Sparkles

  return (
    <article className={`pdc-lab-concept${playing ? '' : ' pdc-lab-motion-paused'}`}>
      <header className="pdc-lab-concept-head">
        <span className="pdc-lab-concept-visual" aria-hidden="true"><Visual size={23} strokeWidth={1.7} /></span>
        <h3>{title}</h3>
        <ImplementationStatusBadge status={status} />
      </header>
      <p className="pdc-lab-concept-blurb">{what}</p>
      <details className="pdc-lab-concept-more">
        <summary>Learn more <ArrowRight size={13} /></summary>
        <div className="pdc-lab-concept-details">
          <div className="pdc-lab-explanation">
            <div><span>What it does</span><p>{what}</p></div>
            <div><span>How AirPulse uses it</span><p>{how}</p></div>
          </div>
          <div className="pdc-lab-evidence">
            <span>Implementation evidence</span>
            <div>{evidence}</div>
          </div>
          <div className="pdc-lab-demo">
            <div className="pdc-lab-demo-head">
              <span><Sparkles size={13} /> Conceptual demonstration · not live execution</span>
              <button
                type="button"
                className="pdc-lab-motion-toggle"
                aria-pressed={!playing}
                aria-label={`${playing ? 'Pause' : 'Play'} ${title} conceptual animation`}
                onClick={() => setPlaying((current) => !current)}
              >
                {playing ? <Pause size={13} /> : <Play size={13} />}
                {playing ? 'Pause' : 'Play'}
              </button>
            </div>
            {children}
          </div>
        </div>
      </details>
    </article>
  )
}

function ArchitectureNode({
  stage,
  selected,
  onSelect,
}: {
  stage: ArchitectureStage
  selected: boolean
  onSelect: () => void
}) {
  return (
    <button
      type="button"
      className={`pdc-lab-architecture-node${stage.activeQuery ? ' is-active' : ''}${selected ? ' is-selected' : ''}`}
      aria-pressed={selected}
      onClick={onSelect}
    >
      <span className="pdc-lab-node-depth" aria-hidden="true" />
      <span className="pdc-lab-node-topline">
        <span className="pdc-lab-node-icon">{stage.icon}</span>
        <span className={`pdc-lab-live-state pdc-lab-live-state--${stage.status.tone}`}>
          <i aria-hidden="true" />{stage.status.label}
        </span>
      </span>
      <span className="pdc-lab-node-title">{stage.title}</span>
      <span className="pdc-lab-node-subtitle">{stage.subtitle}</span>
      <span className="pdc-lab-node-config">{stage.activeQuery ? 'ACTIVE QUERY' : stage.key === 'source' || stage.key === 'kafka' ? 'SERVICE PROBE' : 'CONFIGURED'}</span>
    </button>
  )
}

function ArchitectureDetail({
  stage,
  databaseStatus,
  collectorDetail,
  kafkaDetail,
}: {
  stage: ArchitectureStage
  databaseStatus: string
  collectorDetail?: string
  kafkaDetail?: string
}) {
  const item = stage.item
  const current = batchMetric(item)
  const triggerMs = configuredTriggerMs(item)
  const details = stage.key === 'source'
    ? [
      ['Collector', stage.status.label],
      ['Probe', collectorDetail || 'Not reported'],
      ['Incoming rows', 'Not exposed'],
    ]
    : stage.key === 'kafka'
      ? [
        ['Kafka', stage.status.label],
        ['Probe', kafkaDetail || 'Not reported'],
        ['Topic flow', 'Raw → processed / dead-letter'],
      ]
      : stage.key === 'storage'
        ? [
          ['M11 query', queryState(item).label],
          ['Database', databaseStatus],
          ['Sink writes', 'Per-sink outcomes not exposed'],
        ]
        : [
          ['Spark query', queryState(item).label],
          ['Latest batch', current?.batch === null || current?.batch === undefined ? 'N/A' : `#${number(current.batch, 0)}`],
          ['Input rows', current?.rows === null || current?.rows === undefined ? 'N/A' : number(current.rows, 0)],
          ['Input / processed rate', current?.inputRate === null || current?.inputRate === undefined
            ? 'N/A'
            : `${number(current.inputRate, 2)} / ${number(current.processedRate, 2)} rows/s`],
          ['Batch duration', current?.durationMs === null || current?.durationMs === undefined ? 'N/A' : `${number(current.durationMs, 0)} ms`],
          ['Code trigger interval', triggerMs === null ? 'Not reported' : `${number(triggerMs / 1000, 0)} s`],
        ]

  return (
    <details className="pdc-lab-stage-details">
      <summary><span>Selected stage</span><strong>{stage.title}</strong><span>{stage.activeQuery ? 'Active query' : 'Probe / configuration'} · Details</span></summary>
      <div className="pdc-lab-stage-detail" aria-live="polite">
        <div className="pdc-lab-stage-copy">
          <span className="pdc-lab-kicker">{stage.activeQuery ? 'ACTIVE QUERY' : 'SERVICE / CONFIGURATION EVIDENCE'}</span>
          <p>{stage.explanation}</p>
          <span className="pdc-lab-config-note">Configured path: {stage.configured}</span>
        </div>
        <div className="pdc-lab-stage-metrics">
          {details.map(([label, value]) => (
            <div key={label}><span>{label}</span><strong>{value}</strong></div>
          ))}
        </div>
      </div>
    </details>
  )
}

function ChartEmpty({ children }: { children: ReactNode }) {
  return <div className="pdc-lab-chart-empty"><Activity size={18} /><span>{children}</span></div>
}

function chartTooltipStyle() {
  return {
    backgroundColor: 'var(--color-surface)',
    border: '1px solid var(--color-border)',
    borderRadius: '10px',
    color: 'var(--color-text)',
    boxShadow: 'var(--color-shadow)',
    fontSize: '11px',
  }
}

function formatBestPartition(run: BenchmarkRun): BenchmarkPartition | undefined {
  return run.spark_dataframe_partitions?.reduce<BenchmarkPartition | undefined>(
    (best, item) => !best || item.speedup_vs_sequential > best.speedup_vs_sequential ? item : best,
    undefined,
  )
}

export default function PdcPerformancePage() {
  const [runs, setRuns] = useState<BenchmarkRun[]>([])
  const [selectedRunId, setSelectedRunId] = useState('')
  const [selectedPartitionCount, setSelectedPartitionCount] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [telemetry, setTelemetry] = useState<SparkTelemetryItem[]>([])
  const [telemetryAt, setTelemetryAt] = useState<string | null>(null)
  const [telemetryError, setTelemetryError] = useState<string | null>(null)
  const [system, setSystem] = useState<SystemResponse | null>(null)
  const [systemError, setSystemError] = useState<string | null>(null)
  const [runtimeHistory, setRuntimeHistory] = useState<RuntimeSample[]>([])
  const [runtimeQueryKey, setRuntimeQueryKey] = useState('m10')
  const [selectedStageKey, setSelectedStageKey] = useState<StageKey>('streaming')
  const [runSort, setRunSort] = useState<RunSort>('newest')

  async function load(signal?: AbortSignal) {
    setLoading(true)
    setError(null)
    try {
      const result = await observabilityApi.pdc(signal)
      const items = result.items || []
      setRuns(items)
      setSelectedRunId((current) => items.some((item) => item.run_id === current)
        ? current
        : result.latest_run_id && items.some((item) => item.run_id === result.latest_run_id)
          ? result.latest_run_id
          : items[0]?.run_id || '')
    } catch (reason) {
      if (!signal?.aborted) setError(reason instanceof Error ? reason.message : 'Unable to load PDC benchmark artifacts.')
    } finally {
      if (!signal?.aborted) setLoading(false)
    }
  }

  async function loadTelemetry(signal?: AbortSignal) {
    try {
      const result = await observabilityApi.sparkTelemetry(signal)
      const items = result.items || []
      setTelemetry(items)
      setTelemetryAt(result.observed_at_utc || new Date().toISOString())
      setTelemetryError(null)
      const sample = buildRuntimeSample(items, result.observed_at_utc)
      setRuntimeHistory((current) => {
        if (current.some((entry) => entry.observedAt === sample.observedAt)) return current
        return [...current, sample].slice(-RUNTIME_HISTORY_LIMIT)
      })
    } catch (reason) {
      if (!signal?.aborted) setTelemetryError(reason instanceof Error ? reason.message : 'Unable to load live Spark telemetry.')
    }
  }

  async function loadSystem(signal?: AbortSignal) {
    try {
      setSystem(await observabilityApi.system(signal))
      setSystemError(null)
    } catch (reason) {
      if (!signal?.aborted) setSystemError(reason instanceof Error ? reason.message : 'Unable to load service status.')
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    void load(controller.signal)
    void loadTelemetry(controller.signal)
    void loadSystem(controller.signal)
    const telemetryTimer = window.setInterval(() => void loadTelemetry(controller.signal), 5000)
    const systemTimer = window.setInterval(() => void loadSystem(controller.signal), 15000)
    return () => {
      controller.abort()
      window.clearInterval(telemetryTimer)
      window.clearInterval(systemTimer)
    }
  }, [])

  const selectedRun = runs.find((item) => item.run_id === selectedRunId) || runs[0]
  const partitions = selectedRun?.spark_dataframe_partitions || []
  const fastest = useMemo(
    () => partitions.reduce<BenchmarkPartition | null>(
      (best, item) => !best || item.average_seconds < best.average_seconds ? item : best,
      null,
    ),
    [partitions],
  )
  const selectedPartition = partitions.find((item) => item.partitions === selectedPartitionCount)
    || fastest
    || partitions[0]
  const m8 = findApp(telemetry, 'm8')
  const m10 = findApp(telemetry, 'm10')
  const m11 = findApp(telemetry, 'm11')
  const activeApps = telemetry.filter(queryIsActive).length
  const freshProgressApps = telemetry.filter((item) =>
    item.streaming.available && item.streaming.batch_fresh && !item.streaming.stale,
  ).length
  const reachableApps = telemetry.filter((item) => item.ui.available).length
  const isFixture = selectedRun?.data_classification?.startsWith('TEST_FIXTURE') === true
  const cache = selectedRun?.concept_experiments?.cache
  const rdd = selectedRun?.concept_experiments?.rdd
  const shuffle = selectedRun?.concept_experiments?.shuffle
  const lazy = selectedRun?.concept_experiments?.lazy_evaluation

  const sourceStatus = probeState(system?.components.collector, !!systemError)
  const kafkaStatus = probeState(system?.components.kafka, !!systemError)
  const sparkFallback = probeState(system?.components.spark, !!systemError)
  const databaseStatus = probeState(system?.components.database, !!systemError)

  const stages: ArchitectureStage[] = [
    {
      key: 'source',
      title: 'Data source',
      subtitle: 'Collector · Open-Meteo / CAMS',
      configured: 'Collector publishes observations to Kafka',
      explanation: 'The collector is the configured entry point for provider observations. Its badge comes from the live system-health probe, not from an assumed successful fetch.',
      icon: <Cloud size={18} />,
      status: sourceStatus,
      activeQuery: false,
    },
    {
      key: 'kafka',
      title: 'Kafka',
      subtitle: 'Raw · processed · dead letter',
      configured: 'Topic flow used by M8 / M10 / M11',
      explanation: 'Kafka carries raw observations into M8 and validated data onward to the downstream Spark jobs. The badge is the health API probe; it does not claim per-topic message counts.',
      icon: <Radio size={18} />,
      status: kafkaStatus,
      activeQuery: false,
    },
    {
      key: 'streaming',
      title: 'Spark streaming',
      subtitle: m8?.name || 'M8 · Kafka validation',
      configured: 'M8 reads the raw Kafka topic',
      explanation: 'M8 consumes raw Kafka records and validates them with partition-level processing. Its query and batch figures below come from the live Spark telemetry API.',
      icon: <Workflow size={18} />,
      status: m8 ? queryState(m8) : sparkFallback,
      activeQuery: queryIsActive(m8),
      item: m8,
    },
    {
      key: 'processing',
      title: 'Processing',
      subtitle: m10?.name || 'M10 · Event-time windows',
      configured: 'Five-minute windows · watermark default ten minutes',
      explanation: 'M10 applies event-time windows and a watermark to validated observations. The interval shown is the job-code default; this telemetry API does not expose a runtime override.',
      icon: <Filter size={18} />,
      status: m10 ? queryState(m10) : sparkFallback,
      activeQuery: queryIsActive(m10),
      item: m10,
    },
    {
      key: 'storage',
      title: 'SQLite + Parquet',
      subtitle: m11?.name || 'M11 · Persistence',
      configured: 'M11 foreachBatch sink configuration',
      explanation: 'M11 is configured to persist processed and alert data. Spark query activity and the database probe are visible; individual SQLite and Parquet write outcomes are not exposed here.',
      icon: <Database size={18} />,
      status: m11 ? queryState(m11) : sparkFallback,
      activeQuery: queryIsActive(m11),
      item: m11,
    },
  ]

  const selectedStage = stages.find((stage) => stage.key === selectedStageKey) || stages[2]
  const selectedRuntimeItem = telemetry.find((item) => item.key === runtimeQueryKey) || telemetry[0]
  const currentRuntimeKey = selectedRuntimeItem?.key || runtimeQueryKey
  const runtimeChartData = runtimeHistory.map((sample) => ({
    time: sample.label,
    observedAt: sample.observedAt,
    inputRate: sample.values[currentRuntimeKey]?.inputRate ?? null,
    processedRate: sample.values[currentRuntimeKey]?.processedRate ?? null,
    durationMs: sample.values[currentRuntimeKey]?.durationMs ?? null,
  }))
  const selectedRuntimeMetric = batchMetric(selectedRuntimeItem)
  const hasRateHistory = runtimeChartData.some((sample) => sample.inputRate !== null || sample.processedRate !== null)
  const hasDurationHistory = runtimeChartData.some((sample) => sample.durationMs !== null)
  const triggerIntervalMs = configuredTriggerMs(selectedRuntimeItem)
  const triggerLabel = triggerIntervalMs === null ? 'Not reported' : `${number(triggerIntervalMs / 1000, 0)} s · job-code configuration`

  const benchmarkChartData = selectedRun
    ? [
      {
        name: 'Sequential',
        executionSeconds: finite(selectedRun.sequential?.average_seconds),
        throughput: finite(selectedRun.sequential?.throughput_rows_per_second),
        fill: 'var(--pdc-sequential)',
      },
      ...partitions.map((item) => ({
        name: `Spark · ${item.partitions}p`,
        executionSeconds: finite(item.average_seconds),
        throughput: finite(item.throughput_rows_per_second),
        fill: 'var(--pdc-cyan)',
      })),
    ]
    : []
  const maxExecutionSeconds = Math.max(0, ...benchmarkChartData.map((item) => item.executionSeconds || 0))
  const maxThroughput = Math.max(0, ...benchmarkChartData.map((item) => item.throughput || 0))
  const bestSparkPartition = selectedRun ? formatBestPartition(selectedRun) : undefined
  const allOutputsMatch = partitions.length > 0 && partitions.every((item) => item.output_matches_sequential === true)
  const isSparkSlower = partitions.length > 0
    && partitions.every((item) => finite(item.speedup_vs_sequential) !== null && item.speedup_vs_sequential < 1)

  const sortedRuns = useMemo(() => {
    const copy = [...runs]
    return copy.sort((left, right) => {
      if (runSort === 'rows') return (right.dataset?.rows ?? -1) - (left.dataset?.rows ?? -1)
      if (runSort === 'sequential') return (left.sequential?.average_seconds ?? Number.POSITIVE_INFINITY)
        - (right.sequential?.average_seconds ?? Number.POSITIVE_INFINITY)
      if (runSort === 'speedup') return (formatBestPartition(right)?.speedup_vs_sequential ?? -1)
        - (formatBestPartition(left)?.speedup_vs_sequential ?? -1)
      return (right.created_at_utc || right.run_id).localeCompare(left.created_at_utc || left.run_id)
    })
  }, [runs, runSort])

  return (
    <div className="pdc-page pdc-lab">
      <section className="pdc-lab-hero">
        <div className="pdc-lab-hero-copy">
          <span className="pdc-lab-eyebrow"><Network size={13} /> PDC · AIRPULSE PAKISTAN</span>
          <h1>Apache Spark <span>Performance Lab</span></h1>
          <p>Explore how Spark processes AirPulse observations.</p>
        </div>
        <div className="pdc-lab-hero-status" aria-label="Live Spark summary">
          <div><span><Activity size={14} /> Active queries</span><strong>{telemetry.length ? `${activeApps} / ${telemetry.length}` : 'N/A'}</strong></div>
          <div><span><Gauge size={14} /> Spark UIs</span><strong>{telemetry.length ? `${reachableApps} / ${telemetry.length}` : 'N/A'}</strong></div>
          <div><span><Clock3 size={14} /> Last updated</span><strong>{timestamp(telemetryAt)}</strong></div>
        </div>
        <button
          type="button"
          className="pdc-lab-refresh"
          onClick={() => {
            void load()
            void loadTelemetry()
            void loadSystem()
          }}
          disabled={loading}
          aria-label="Refresh PDC lab data"
        >
          <RefreshCw size={15} />
        </button>
        {error && <p className="pdc-lab-error" role="alert">Benchmark data could not be loaded: {error}</p>}
      </section>

      <section className="pdc-lab-panel pdc-lab-architecture" aria-labelledby="pdc-architecture-title">
        <header className="pdc-lab-section-head">
          <div>
            <span className="pdc-lab-kicker">ARCHITECTURE</span>
            <h2 id="pdc-architecture-title">Spark data pipeline</h2>
          </div>
          <span className="pdc-lab-snapshot">Live service status · conceptual flow</span>
        </header>
        {systemError && <p className="pdc-lab-inline-error" role="alert">System-health probe failed: {systemError}</p>}
        <div className="pdc-lab-architecture-flow" aria-label="AirPulse Spark pipeline">
          {stages.map((stage, index) => (
            <div className="pdc-lab-architecture-step" key={stage.key}>
              <ArchitectureNode
                stage={stage}
                selected={stage.key === selectedStageKey}
                onSelect={() => setSelectedStageKey(stage.key)}
              />
              {index < stages.length - 1 && <span className="pdc-lab-connector" aria-hidden="true"><i /></span>}
            </div>
          ))}
        </div>
        <ArchitectureDetail
          stage={selectedStage}
          databaseStatus={databaseStatus.label}
          collectorDetail={system?.details?.collector?.basis}
          kafkaDetail={system?.details?.kafka?.basis}
        />
        <div className="pdc-lab-architecture-legend">
          <span><i className="pdc-lab-state-dot pdc-lab-state-dot--active" /> Active query</span>
          <span><i className="pdc-lab-state-dot pdc-lab-state-dot--probe" /> Service probe</span>
          <span><i className="pdc-lab-state-dot pdc-lab-state-dot--configured" /> Configured stage · not a write confirmation</span>
        </div>
      </section>

      <section className="pdc-lab-section" aria-labelledby="pdc-concepts-title">
        <header className="pdc-lab-section-head">
          <div>
            <span className="pdc-lab-kicker">SPARK CONCEPTS</span>
            <h2 id="pdc-concepts-title">Learn the essentials</h2>
          </div>
          <span className="pdc-lab-section-count">Select “Learn more” for details</span>
        </header>
        <div className="pdc-lab-concept-grid">
          <ConceptCard
            index="01"
            title="RDD"
            status="Implemented"
            what="A distributed collection processed through transformations."
            how="The saved benchmark parallelizes fixture rows into two configured RDD partitions, then applies filter → map → reduceByKey. M8 also validates Kafka records with mapPartitions."
            evidence={<div className="pdc-lab-evidence-pills"><span>{number(selectedRun?.dataset?.rows, 0)} selected artifact rows</span><span>{rdd ? `${number(rdd.elapsed_seconds)} s measured RDD run` : 'RDD timing · N/A'}</span><span>Output match · {rdd?.output_matches_sequential === true ? 'yes' : rdd?.output_matches_sequential === false ? 'no' : 'N/A'}</span></div>}
          >
            <div className="pdc-lab-rdd-demo">
              <div className="pdc-lab-input-stack"><span className="pdc-lab-kicker">FIXTURE INPUT</span><div className="pdc-lab-record-slivers"><i /><i /><i /><i /></div><small>Conceptual records · not actual rows</small></div>
              <ArrowRight className="pdc-lab-demo-arrow" size={16} />
              <div className="pdc-lab-rdd-partitions">
                {Array.from({ length: RDD_BENCHMARK_PARTITIONS }, (_, index) => (
                  <div className="pdc-lab-partition-block" key={index}><span>RDD partition {index + 1}</span><i /><i /><i /></div>
                ))}
              </div>
              <ArrowRight className="pdc-lab-demo-arrow" size={16} />
              <div className="pdc-lab-op-stack"><span>filter</span><span>map</span><span>reduceByKey</span><small>collect · bounded aggregate</small></div>
            </div>
            <p className="pdc-lab-caption">The runner configures two RDD partitions; the artifact does not report row allocation per partition.</p>
          </ConceptCard>

          <ConceptCard
            index="02"
            title="DataFrame"
            status="Implemented"
            what="Structured rows and columns optimized by Spark SQL."
            how="M10 parses Kafka payloads into a schema, derives event_time and groups observations for windowed aggregation. The saved benchmark includes DataFrame and Spark SQL measurements."
            evidence={<div className="pdc-lab-evidence-pills"><span>Spark SQL · {selectedRun?.concept_experiments?.spark_sql?.elapsed_seconds != null ? `${number(selectedRun.concept_experiments.spark_sql.elapsed_seconds)} s` : 'N/A'}</span><span>Matches sequential · {selectedRun?.concept_experiments?.spark_sql?.output_matches_sequential === true ? 'yes' : selectedRun?.concept_experiments?.spark_sql?.output_matches_sequential === false ? 'no' : 'N/A'}</span></div>}
          >
            <div className="pdc-lab-dataframe-demo">
              <div className="pdc-lab-mini-table">
                <div className="pdc-lab-mini-table-row pdc-lab-mini-table-head">{CANONICAL_SCHEMA.slice(0, 4).map((field) => <span key={field.field}>{field.field}</span>)}</div>
                <div className="pdc-lab-mini-table-row">{CANONICAL_SCHEMA.slice(0, 4).map((field) => <i key={field.field}>{field.type}</i>)}</div>
              </div>
              <div className="pdc-lab-transform-row"><span>parse schema</span><ArrowRight size={14} /><span>derive event_time</span><ArrowRight size={14} /><span>window aggregate</span></div>
              <div className="pdc-lab-dataframe-result"><Table2 size={16} /><span>Typed columns → optimized plan</span></div>
            </div>
            <div className="pdc-lab-schema-note"><strong>M10 code-defined schema</strong><span>event_time is derived from observed_at_utc; the complete field list appears below.</span></div>
          </ConceptCard>

          <ConceptCard
            index="03"
            title="Structured Streaming"
            status="Implemented"
            what="Continuously process incoming records in small batches."
            how="M8 validates raw Kafka data, M10 computes event-time aggregates and M11 consumes processed and alert topics for persistence. The jobs configure streaming checkpoints."
            evidence={<div className="pdc-lab-evidence-pills"><span>{activeApps} active queries</span><span>{freshProgressApps} fresh progress snapshots</span><span>Snapshot · {timestamp(telemetryAt)}</span></div>}
          >
            <div className="pdc-lab-stream-demo">
              {[
                { label: 'M8 · Validate', item: m8 },
                { label: 'M10 · Window', item: m10 },
                { label: 'M11 · Persist', item: m11 },
              ].map(({ label, item }) => {
                const batch = batchMetric(item)
                return (
                  <div className="pdc-lab-stream-node" key={label}>
                    <span>{label}</span>
                    <StatusPill label={queryState(item).label} tone={queryState(item).tone} />
                    <strong>{batch?.batch === null || batch?.batch === undefined ? 'Batch · N/A' : `Batch #${number(batch.batch, 0)}`}</strong>
                    <small>{batch?.rows === null || batch?.rows === undefined ? 'Fresh rows · N/A' : `${number(batch.rows, 0)} input rows`}</small>
                  </div>
                )
              })}
            </div>
            <p className="pdc-lab-caption">Query activity, latest batch rows and fresh progress are different signals; zero-row batches remain visible as zero.</p>
          </ConceptCard>

          <ConceptCard
            index="04"
            title="Event-Time Windows"
            status="Implemented"
            what="Group observations by when they occurred."
            how="M10 groups event_time into five-minute tumbling windows and aggregates by city, pollutant, unit, provider and data type."
            evidence={<div className="pdc-lab-evidence-pills"><span>M10 query · {queryState(m10).label}</span><span>Window default · 5 minutes</span><span>Window output counts · not exposed</span></div>}
          >
            <div className="pdc-lab-window-demo">
              <div className="pdc-lab-timeline"><span>Earlier event time</span><i /><span>Later event time</span><b className="pdc-lab-timeline-particle" /></div>
              <div className="pdc-lab-window-groups"><div><strong>Window A</strong><span>00–05 min</span><i /></div><div><strong>Window B</strong><span>05–10 min</span><i /></div><div><strong>Window C</strong><span>10–15 min</span><i /></div></div>
            </div>
          </ConceptCard>

          <ConceptCard
            index="05"
            title="Watermarking"
            status="Implemented"
            what="Bound window state while allowing late events."
            how="M10 applies withWatermark to event_time. The code default allows ten minutes of lateness; events behind the current watermark may be dropped from window results."
            evidence={<div className="pdc-lab-evidence-pills"><span>Code default · 10 minutes</span><span>Late-event counts · not exposed</span><span>Runtime override · not reported</span></div>}
          >
            <div className="pdc-lab-watermark-demo">
              <div className="pdc-lab-watermark-axis"><span>Older event</span><div><i className="pdc-lab-on-time-zone" /><i className="pdc-lab-watermark-cutoff" /><i className="pdc-lab-late-zone" /><b className="pdc-lab-event-dot pdc-lab-event-dot--ontime" /><b className="pdc-lab-event-dot pdc-lab-event-dot--late" /></div><span>Newer event</span></div>
              <div className="pdc-lab-watermark-legend"><span><i className="pdc-lab-on-time-key" />Allowed lateness</span><span><i className="pdc-lab-late-key" />Behind watermark · may be dropped</span></div>
            </div>
          </ConceptCard>

          <ConceptCard
            index="06"
            title="Caching & Persistence"
            status="Implemented"
            what="Reuse computed data and persist pipeline output."
            how="The benchmark materializes a MEMORY_ONLY cached DataFrame for repeated actions. M11 writes processed and alert records to SQLite and Parquet using foreachBatch."
            evidence={<div className="pdc-lab-evidence-pills"><span>Storage level · {cache?.storage_level || 'N/A'}</span><span>M11 · {queryState(m11).label}</span><span>Sink write success · not exposed</span></div>}
          >
            <div className="pdc-lab-cache-demo">
              <div className="pdc-lab-cache-flow"><span>DataFrame</span><ArrowRight size={13} /><span>MEMORY_ONLY</span><ArrowRight size={13} /><span>Repeated action</span><i className="pdc-lab-cache-pulse" /></div>
              <div className="pdc-lab-cache-compare">
                {[
                  { label: 'Without cache', value: finite(cache?.no_cache_average_seconds) },
                  { label: 'Cached', value: finite(cache?.cached_average_seconds) },
                ].map((entry) => {
                  const max = Math.max(finite(cache?.no_cache_average_seconds) || 0, finite(cache?.cached_average_seconds) || 0)
                  return <div className="pdc-lab-cache-row" key={entry.label}><span>{entry.label}</span><i><b style={{ width: barWidth(entry.value, max) }} /></i><strong>{entry.value === null ? 'N/A' : `${number(entry.value)} s`}</strong></div>
                })}
              </div>
              <div className="pdc-lab-storage-targets"><span><Database size={14} /> SQLite · <code>data/airpulse.db</code></span><span><Layers3 size={14} /> Parquet · <code>data/parquet</code></span></div>
            </div>
          </ConceptCard>

          <ConceptCard
            index="07"
            title="Parallel Processing"
            status="Implemented"
            what="Run partition work concurrently across tasks."
            how="The selected saved benchmark contains a DataFrame partition sweep. Runtime task counts and saved local-worker configuration are displayed as separate evidence."
            evidence={<div className="pdc-lab-evidence-pills"><span>Master · {selectedRun?.methodology?.spark_master || 'N/A'}</span><span>Configured local workers · {number(selectedRun?.methodology?.local_worker_count_for_efficiency, 0)}</span><span>Live executors · {telemetry.filter((item) => typeof item.ui.executors === 'number').length ? number(telemetry.reduce((total, item) => total + (item.ui.executors || 0), 0), 0) : 'N/A'}</span></div>}
          >
            <div className="pdc-lab-partition-demo">
              <div className="pdc-lab-partition-controls" role="group" aria-label="Select recorded benchmark partition count">
                {partitions.map((item) => (
                  <button
                    type="button"
                    key={item.partitions}
                    aria-pressed={selectedPartition?.partitions === item.partitions}
                    onClick={() => setSelectedPartitionCount(item.partitions)}
                  >{item.partitions}p</button>
                ))}
                {!partitions.length && <span>No partition measurements in this artifact.</span>}
              </div>
              {selectedPartition ? (
                <div className="pdc-lab-partition-board" aria-label={`${selectedPartition.partitions} recorded partitions`}>
                  {Array.from({ length: selectedPartition.partitions }, (_, index) => <div className="pdc-lab-partition-tile" key={index}><span>P{index + 1}</span><i /><small>configured slice</small></div>)}
                </div>
              ) : <ChartEmpty>No partition configuration reported by this benchmark.</ChartEmpty>}
              <div className="pdc-lab-parallel-summary">
                <span>Selected configuration<strong>{selectedPartition ? `${number(selectedPartition.partitions, 0)} partitions` : 'N/A'}</strong></span>
                <span>Live active tasks<strong>{telemetry.length ? number(telemetry.reduce((total, item) => total + (item.ui.tasks?.active || 0), 0), 0) : 'N/A'}</strong></span>
                <span>Run output check<strong>{selectedPartition?.output_matches_sequential === true ? 'Match' : selectedPartition?.output_matches_sequential === false ? 'Mismatch' : 'N/A'}</strong></span>
              </div>
            </div>
            <p className="pdc-lab-caption">Partition tiles show the saved configuration, not a measured per-partition row distribution.</p>
          </ConceptCard>

          <ConceptCard
            index="08"
            title="Benchmarking"
            status="Implemented"
            what="Compare equivalent work, execution time, and results."
            how="AirPulse stores the sequential baseline, DataFrame partition sweep, throughput and correctness flags in saved benchmark artifacts."
            evidence={<div className="pdc-lab-evidence-pills"><span>Run · {selectedRun?.run_id || 'N/A'}</span><span>{number(selectedRun?.methodology?.trials, 0)} trials reported</span><span>All Spark outputs match · {allOutputsMatch ? 'yes' : 'not fully reported'}</span></div>}
          >
            <div className="pdc-lab-benchmark-demo">
              {benchmarkChartData.length ? benchmarkChartData.map((item) => (
                <div className="pdc-lab-benchmark-bar" key={item.name}>
                  <span>{item.name}</span>
                  <i><b style={{ width: barWidth(item.executionSeconds, maxExecutionSeconds), background: item.fill }} /></i>
                  <strong>{item.executionSeconds === null ? 'N/A' : `${number(item.executionSeconds)} s`}</strong>
                </div>
              )) : <ChartEmpty>No saved benchmark values are available.</ChartEmpty>}
              <small>Saved artifact values only · not live streaming performance</small>
            </div>
          </ConceptCard>
        </div>
      </section>

      <section className="pdc-lab-section" aria-labelledby="pdc-benchmark-title">
        <header className="pdc-lab-section-head pdc-lab-section-head--controls">
          <div>
            <span className="pdc-lab-kicker">SAVED BENCHMARK</span>
            <h2 id="pdc-benchmark-title">Sequential vs Spark</h2>
          </div>
          <label className="pdc-lab-select">
            Benchmark run
            <select
              aria-label="Benchmark run"
              value={selectedRun?.run_id || ''}
              onChange={(event) => {
                setSelectedRunId(event.target.value)
                setSelectedPartitionCount(null)
              }}
              disabled={!runs.length}
            >
              {runs.map((run) => <option value={run.run_id} key={run.run_id}>{run.run_id} · {timestamp(run.created_at_utc)}</option>)}
            </select>
          </label>
        </header>
        {selectedRun && (
          <div className={`pdc-lab-artifact-banner${isFixture ? ' is-fixture' : ''}`}>
            <div className="pdc-lab-artifact-icon"><BarChart3 size={15} /></div>
            <div><strong>{isFixture ? 'Deterministic test fixture · not air-quality observations' : selectedRun.data_classification || 'Classification not reported'}</strong><p>{number(selectedRun.dataset?.rows, 0)} benchmark rows · saved measurements, separate from live telemetry.</p></div>
          </div>
        )}
        {isSparkSlower && (
          <div className="pdc-lab-result-note"><Zap size={15} /><span>Spark was slower than the sequential baseline in every measured partition configuration.</span></div>
        )}
        {selectedRun ? (
          <>
            <div className="pdc-lab-benchmark-kpis">
              <LabMetric label="Rows" value={number(selectedRun.dataset?.rows, 0)} detail="Benchmark input" />
              <LabMetric label="Sequential" value={selectedRun.sequential?.average_seconds == null ? 'N/A' : `${number(selectedRun.sequential.average_seconds)} s`} detail="Average time" />
              <LabMetric label="Fastest Spark" value={bestSparkPartition ? `${number(bestSparkPartition.average_seconds)} s` : 'N/A'} detail={bestSparkPartition ? `${number(bestSparkPartition.partitions, 0)} partitions` : 'No timing reported'} />
              <LabMetric label="Output" value={allOutputsMatch ? 'Matches' : 'N/A'} detail="Compared with baseline" />
            </div>
            <article className="pdc-lab-chart-card pdc-lab-benchmark-chart">
              <header><div><h3>Execution time by partition count</h3><span>Seconds · lower is faster · saved artifact</span></div><Clock3 size={16} /></header>
              {benchmarkChartData.length ? (
                <div className="pdc-lab-chart">
                  <ResponsiveContainer width="100%" height={220}>
                    <BarChart data={benchmarkChartData} layout="vertical" margin={{ top: 5, right: 22, bottom: 5, left: 12 }}>
                      <CartesianGrid stroke="var(--color-border)" strokeDasharray="3 5" horizontal={false} />
                      <XAxis type="number" domain={[0, maxExecutionSeconds || 'auto']} tick={{ fill: 'var(--color-text-muted)', fontSize: 10 }} tickFormatter={(value) => `${number(value, 1)}s`} />
                      <YAxis type="category" dataKey="name" width={88} tick={{ fill: 'var(--color-text-muted)', fontSize: 10 }} />
                      <Tooltip contentStyle={chartTooltipStyle()} formatter={(value) => [`${number(value)} s`, 'Execution time']} />
                      <Bar dataKey="executionSeconds" name="Execution time" radius={[0, 6, 6, 0]} maxBarSize={22}>
                        {benchmarkChartData.map((entry) => <Cell key={entry.name} fill={entry.fill} />)}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : <ChartEmpty>No measured execution times reported.</ChartEmpty>}
            </article>
            <div className="pdc-lab-partition-overview">
              <div className="pdc-lab-partition-overview-head">
                <span>Partition comparison</span>
                <span>{selectedPartition?.output_matches_sequential === true ? 'Output matches baseline' : selectedPartition?.output_matches_sequential === false ? 'Output mismatch' : 'Output comparison N/A'}</span>
              </div>
              <div className="pdc-lab-partition-controls" role="group" aria-label="Select benchmark partition count">
                {partitions.map((item) => (
                  <button
                    type="button"
                    key={item.partitions}
                    aria-pressed={selectedPartition?.partitions === item.partitions}
                    onClick={() => setSelectedPartitionCount(item.partitions)}
                  >{item.partitions}</button>
                ))}
                {!partitions.length && <span>No partition measurements reported.</span>}
              </div>
              <div className="pdc-lab-partition-selection">
                <strong>{selectedPartition ? `${number(selectedPartition.partitions, 0)} partitions · ${number(selectedPartition.average_seconds)} s` : 'N/A'}</strong>
                <span>{selectedPartition?.speedup_vs_sequential == null ? 'Speedup N/A' : `${number(selectedPartition.speedup_vs_sequential, 4)}× speedup`}</span>
              </div>
            </div>
            <details className="pdc-lab-more pdc-lab-benchmark-details">
              <summary>View benchmark details <ArrowRight size={14} /></summary>
              <div className="pdc-lab-more-content">
              <article className="pdc-lab-chart-card">
                <header><div><h3>Throughput</h3><span>Rows per second · measured artifact</span></div><Activity size={16} /></header>
                {benchmarkChartData.some((item) => item.throughput !== null) ? (
                  <div className="pdc-lab-chart">
                    <ResponsiveContainer width="100%" height={280}>
                      <BarChart data={benchmarkChartData} layout="vertical" margin={{ top: 8, right: 24, bottom: 8, left: 16 }}>
                        <CartesianGrid stroke="var(--color-border)" strokeDasharray="3 5" horizontal={false} />
                        <XAxis type="number" domain={[0, maxThroughput || 'auto']} tick={{ fill: 'var(--color-text-muted)', fontSize: 10 }} tickFormatter={(value) => number(value, 0)} />
                        <YAxis type="category" dataKey="name" width={94} tick={{ fill: 'var(--color-text-muted)', fontSize: 10 }} />
                        <Tooltip contentStyle={chartTooltipStyle()} formatter={(value) => [`${number(value, 0)} rows/s`, 'Throughput']} />
                        <Bar dataKey="throughput" name="Throughput" radius={[0, 6, 6, 0]} maxBarSize={24}>
                          {benchmarkChartData.map((entry) => <Cell key={entry.name} fill={entry.fill} />)}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                ) : <ChartEmpty>Throughput was not reported for this run.</ChartEmpty>}
              </article>
            <div className="pdc-lab-table-wrap">
              <table className="pdc-lab-table">
                <caption>Partition-wise benchmark measurements for {selectedRun.run_id}</caption>
                <thead><tr><th>Mode</th><th>Partitions</th><th>Average (s)</th><th>Throughput (rows/s)</th><th>Speedup</th><th>Output</th></tr></thead>
                <tbody>
                  <tr><td>Sequential Python</td><td>N/A</td><td>{number(selectedRun.sequential?.average_seconds)}</td><td>{number(selectedRun.sequential?.throughput_rows_per_second, 0)}</td><td>Baseline</td><td>Reference</td></tr>
                  {partitions.map((item) => <tr key={item.partitions}><td>Spark DataFrame</td><td>{number(item.partitions, 0)}</td><td>{number(item.average_seconds)}</td><td>{number(item.throughput_rows_per_second, 0)}</td><td>{item.speedup_vs_sequential == null ? 'N/A' : `${number(item.speedup_vs_sequential, 4)}×`}</td><td>{item.output_matches_sequential === true ? <span className="pdc-lab-match"><CheckCircle2 size={13} /> Match</span> : item.output_matches_sequential === false ? 'Mismatch' : 'N/A'}</td></tr>)}
                  {!partitions.length && <tr><td colSpan={6}>No partition measurements are present in this artifact.</td></tr>}
                </tbody>
              </table>
            </div>
            <p className="pdc-lab-footnote">Spark startup / warmup · {selectedRun.methodology?.spark_startup_and_warmup_seconds == null ? 'N/A' : `${number(selectedRun.methodology.spark_startup_and_warmup_seconds)} s`}. Configured master · {selectedRun.methodology?.spark_master || 'N/A'}. A speedup below 1× means Spark took longer in this run.</p>
              </div>
            </details>
          </>
        ) : <ChartEmpty>{error ? 'Benchmark artifacts are unavailable because the API request failed.' : 'No saved benchmark artifact is available. Charts remain empty rather than generating example values.'}</ChartEmpty>}
      </section>

      <section className="pdc-lab-section" aria-labelledby="pdc-stream-analytics-title">
        <header className="pdc-lab-section-head pdc-lab-section-head--controls">
          <div>
            <span className="pdc-lab-kicker">LIVE SPARK RUNTIME · 5-SECOND REFRESH</span>
            <h2 id="pdc-stream-analytics-title">Streaming status</h2>
          </div>
          <label className="pdc-lab-select">
            Spark query
            <select aria-label="Spark query for runtime charts" value={selectedRuntimeItem?.key || ''} onChange={(event) => setRuntimeQueryKey(event.target.value)} disabled={!telemetry.length}>
              {telemetry.map((item) => <option value={item.key} key={item.key}>{item.name}</option>)}
            </select>
          </label>
        </header>
        {telemetryError && <p className="pdc-lab-inline-error" role="alert">Spark telemetry request failed: {telemetryError}</p>}
        <div className="pdc-lab-runtime-summary">
          <span>{selectedRuntimeItem?.name || 'No Spark query selected'}</span>
          <StatusPill label={queryState(selectedRuntimeItem).label} tone={queryState(selectedRuntimeItem).tone} />
          <small>Updated {timestamp(telemetryAt)}</small>
        </div>
        <div className="pdc-lab-runtime-metrics">
          <LabMetric label="Latest batch" value={selectedRuntimeMetric?.batch == null ? 'N/A' : `#${number(selectedRuntimeMetric.batch, 0)}`} detail="Fresh Spark progress" />
          <LabMetric label="Input rows" value={selectedRuntimeMetric?.rows == null ? 'N/A' : number(selectedRuntimeMetric.rows, 0)} detail="Latest micro-batch" />
          <LabMetric label="Input / processed" value={selectedRuntimeMetric?.inputRate == null ? 'N/A' : `${number(selectedRuntimeMetric.inputRate, 2)} / ${number(selectedRuntimeMetric.processedRate, 2)}`} detail="Rows per second" />
          <LabMetric label="Batch duration" value={selectedRuntimeMetric?.durationMs == null ? 'N/A' : `${number(selectedRuntimeMetric.durationMs, 0)} ms`} detail="Latest micro-batch" />
          <LabMetric label="Trigger interval" value={triggerIntervalMs == null ? 'N/A' : `${number(triggerIntervalMs / 1000, 0)} s`} detail="Job-code configuration" />
        </div>
        <details className="pdc-lab-more pdc-lab-runtime-details">
          <summary>View observed runtime trends <ArrowRight size={14} /></summary>
          <div className="pdc-lab-more-content">
        <p className="pdc-lab-runtime-history-note">Charts use real telemetry snapshots captured during this page session; they are not historical backend data.</p>
        <div className="pdc-lab-chart-grid">
          <article className="pdc-lab-chart-card">
            <header><div><h3>Input vs processed rate</h3><span>Rows per second · fresh batch progress</span></div><Activity size={16} /></header>
            {hasRateHistory ? (
              <div className="pdc-lab-chart">
                <ResponsiveContainer width="100%" height={280}>
                  <LineChart data={runtimeChartData} margin={{ top: 12, right: 16, bottom: 8, left: 4 }}>
                    <CartesianGrid stroke="var(--color-border)" strokeDasharray="3 5" />
                    <XAxis dataKey="time" tick={{ fill: 'var(--color-text-muted)', fontSize: 9 }} minTickGap={20} />
                    <YAxis tick={{ fill: 'var(--color-text-muted)', fontSize: 9 }} width={48} />
                    <Tooltip contentStyle={chartTooltipStyle()} formatter={(value, name) => [`${number(value, 2)} rows/s`, name]} labelFormatter={(label) => `Observed ${label}`} />
                    <Legend wrapperStyle={{ color: 'var(--color-text-muted)', fontSize: 10 }} />
                    <Line type="monotone" dataKey="inputRate" name="Input rate" stroke="var(--pdc-cyan)" strokeWidth={2.5} dot={{ r: 3 }} connectNulls={false} />
                    <Line type="monotone" dataKey="processedRate" name="Processed rate" stroke="var(--pdc-violet)" strokeWidth={2.5} dot={{ r: 3 }} connectNulls={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : <ChartEmpty>{runtimeHistory.length < 2 ? 'Collecting observed snapshots. Rates appear when fresh progress is available.' : 'No fresh input or processed-rate samples are available for this query.'}</ChartEmpty>}
          </article>
          <article className="pdc-lab-chart-card">
            <header><div><h3>Batch duration versus trigger</h3><span>Milliseconds · actual duration and code-configured interval</span></div><Timer size={16} /></header>
            {hasDurationHistory ? (
              <div className="pdc-lab-chart">
                <ResponsiveContainer width="100%" height={280}>
                  <ComposedChart data={runtimeChartData} margin={{ top: 12, right: 18, bottom: 8, left: 4 }}>
                    <CartesianGrid stroke="var(--color-border)" strokeDasharray="3 5" />
                    <XAxis dataKey="time" tick={{ fill: 'var(--color-text-muted)', fontSize: 9 }} minTickGap={20} />
                    <YAxis tick={{ fill: 'var(--color-text-muted)', fontSize: 9 }} width={48} tickFormatter={(value) => `${number(value, 0)}ms`} />
                    <Tooltip contentStyle={chartTooltipStyle()} formatter={(value, name) => [`${number(value, 0)} ms`, name]} labelFormatter={(label) => `Observed ${label}`} />
                    {triggerIntervalMs !== null && <ReferenceLine y={triggerIntervalMs} stroke="var(--pdc-violet)" strokeDasharray="6 4" label={{ value: `Code trigger ${number(triggerIntervalMs / 1000, 0)}s`, fill: 'var(--pdc-violet)', fontSize: 9, position: 'insideTopRight' }} />}
                    <Line type="monotone" dataKey="durationMs" name="Batch execution" stroke="var(--pdc-cyan)" strokeWidth={2.5} dot={{ r: 3 }} connectNulls={false} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            ) : <ChartEmpty>{triggerIntervalMs === null ? 'Trigger interval is not reported for this query.' : `Collecting actual batch durations; configured code trigger is ${triggerLabel}.`}</ChartEmpty>}
            <p className="pdc-lab-chart-note">Trigger interval is configured in the Spark job, not measured by this API.</p>
          </article>
        </div>
          </div>
        </details>
      </section>

      <section className="pdc-lab-section" aria-labelledby="pdc-evidence-title">
        <details className="pdc-lab-more pdc-lab-technical">
          <summary><Layers3 size={15} /> Technical evidence · queries, schemas and benchmark runs <ArrowRight size={14} /></summary>
          <div className="pdc-lab-technical-content">
        <header className="pdc-lab-section-head">
          <div><span className="pdc-lab-kicker">IMPLEMENTATION EVIDENCE</span><h2 id="pdc-evidence-title">Code and live API evidence</h2><p>Code status does not confirm sink write success.</p></div>
          <span className="pdc-lab-section-count">CODE + LIVE API</span>
        </header>

        <article className="pdc-lab-evidence-panel">
          <header><div><h3>Concept implementation status</h3><span>Implementation status is based on the project code.</span></div><Layers3 size={16} /></header>
          <div className="pdc-lab-table-wrap">
            <table className="pdc-lab-table">
              <caption>Apache Spark concepts and their AirPulse implementation status</caption>
              <thead><tr><th>Concept</th><th>Status</th><th>Project evidence</th><th>Runtime evidence</th></tr></thead>
              <tbody>
                {CONCEPTS.map((concept, index) => {
                  const evidence = [
                    'RDD benchmark + M8 mapPartitions',
                    'M10 typed schema + Spark SQL benchmark',
                    'M8 / M10 / M11 Kafka micro-batch queries',
                    'M10 event-time aggregation',
                    'M10 withWatermark code default',
                    'MEMORY_ONLY benchmark + M11 sinks',
                    'Saved partition sweep + Spark UI task counts',
                    'Saved sequential / Spark timing artifacts',
                  ][index]
                  const runtime = index === 2 ? `${telemetry.length} telemetry entries · ${freshProgressApps} fresh`
                    : index === 3 || index === 4 ? queryState(m10).label
                      : index === 5 || index === 6 ? queryState(m11).label
                        : index === 7 ? `${runs.length} saved runs` : 'Code / artifact evidence'
                  return <tr key={concept.index}><td><span className="pdc-lab-table-index">{concept.index}</span>{concept.title}</td><td><ImplementationStatusBadge status={concept.status} /></td><td>{evidence}</td><td>{runtime}</td></tr>
                })}
              </tbody>
            </table>
          </div>
        </article>

        <article className="pdc-lab-evidence-panel">
          <header><div><h3>Live Spark query status</h3><span>Current UI counters and fresh batch progress from the telemetry API.</span></div><Activity size={16} /></header>
          {telemetryError && <p className="pdc-lab-inline-error" role="alert">Runtime table may be stale: {telemetryError}</p>}
          <div className="pdc-lab-table-wrap">
            <table className="pdc-lab-table pdc-lab-runtime-table">
              <caption>Runtime Spark UI and Structured Streaming measurements</caption>
              <thead><tr><th>Application</th><th>Query / UI</th><th>Jobs</th><th>Stages</th><th>Tasks</th><th>Executors</th><th>Latest batch</th><th>Input rows</th><th>Input / processed (rows/s)</th><th>Duration / trigger</th></tr></thead>
              <tbody>
                {telemetry.map((item) => {
                  const metric = batchMetric(item)
                  const trigger = configuredTriggerMs(item)
                  return (
                    <tr key={item.key}>
                      <td><strong>{item.name}</strong><small>Spark UI · port {item.port}{item.ui.application?.id ? ` · ${item.ui.application.id}` : ''}</small></td>
                      <td><StatusPill label={queryState(item).label} tone={queryState(item).tone} /><small>{item.ui.available ? 'UI reachable' : item.ui.note || 'UI unavailable'}</small></td>
                      <td>{item.ui.jobs ? `${number(item.ui.jobs.total, 0)} total` : 'N/A'}<small>{item.ui.jobs ? `${number(item.ui.jobs.running, 0)} running · ${number(item.ui.jobs.failed, 0)} failed` : 'Not reported'}</small></td>
                      <td>{item.ui.stages ? `${number(item.ui.stages.total, 0)} total` : 'N/A'}<small>{item.ui.stages ? `${number(item.ui.stages.active, 0)} active · ${number(item.ui.stages.failed, 0)} failed` : 'Not reported'}</small></td>
                      <td>{item.ui.tasks ? `${number(item.ui.tasks.total, 0)} total` : 'N/A'}<small>{item.ui.tasks ? `${number(item.ui.tasks.completed, 0)} complete · ${number(item.ui.tasks.active, 0)} active` : 'Not reported'}</small></td>
                      <td>{typeof item.ui.executors === 'number' ? number(item.ui.executors, 0) : 'N/A'}</td>
                      <td>{metric?.batch === null || metric?.batch === undefined ? 'N/A' : `#${number(metric.batch, 0)}`}<small>{timestamp(item.streaming.timestamp || item.streaming.last_batch_timestamp)}</small></td>
                      <td>{metric?.rows === null || metric?.rows === undefined ? 'N/A' : number(metric.rows, 0)}</td>
                      <td>{metric?.inputRate === null || metric?.inputRate === undefined ? 'N/A' : `${number(metric.inputRate, 2)} / ${number(metric.processedRate, 2)}`}</td>
                      <td>{metric?.durationMs === null || metric?.durationMs === undefined ? 'N/A' : `${number(metric.durationMs, 0)} ms`}<small>{trigger === null ? 'Trigger · N/A' : `Trigger · ${number(trigger / 1000, 0)} s configured`}</small></td>
                    </tr>
                  )
                })}
                {!telemetry.length && <tr><td colSpan={10}>{telemetryError ? 'Telemetry is unavailable; no current query rows can be shown.' : 'Waiting for the first telemetry response.'}</td></tr>}
              </tbody>
            </table>
          </div>
          {telemetry.some((item) => item.ui.note || item.streaming.note) && <div className="pdc-lab-query-notes">{telemetry.flatMap((item) => [item.ui.note, item.streaming.note].filter((note): note is string => !!note).map((note) => <span key={`${item.key}-${note}`}><strong>{item.name}:</strong> {note}</span>))}</div>}
        </article>

        <article className="pdc-lab-evidence-panel">
          <header><div><h3>Saved benchmark runs</h3><span>Sort the API artifacts by run date, input size, baseline time or best recorded speedup.</span></div>
            <label className="pdc-lab-sort">Sort by
              <select aria-label="Sort benchmark runs" value={runSort} onChange={(event) => setRunSort(event.target.value as RunSort)}>
                <option value="newest">Newest first</option><option value="rows">Input rows</option><option value="sequential">Sequential time</option><option value="speedup">Best Spark speedup</option>
              </select>
            </label>
          </header>
          <div className="pdc-lab-table-wrap">
            <table className="pdc-lab-table">
              <caption>Saved benchmark summary artifacts from the PDC API</caption>
              <thead><tr><th>Run</th><th>Created</th><th>Classification</th><th>Rows</th><th>Sequential (s)</th><th>Best Spark (s)</th><th>Best speedup</th><th>Output match</th></tr></thead>
              <tbody>
                {sortedRuns.map((run) => {
                  const best = formatBestPartition(run)
                  const outputsMatch = run.spark_dataframe_partitions?.length
                    ? run.spark_dataframe_partitions.every((item) => item.output_matches_sequential === true)
                    : false
                  return <tr key={run.run_id}><td><button className="pdc-lab-run-link" type="button" onClick={() => { setSelectedRunId(run.run_id); setSelectedPartitionCount(null) }}>{run.run_id}</button></td><td>{timestamp(run.created_at_utc)}</td><td>{run.data_classification || 'N/A'}</td><td>{number(run.dataset?.rows, 0)}</td><td>{number(run.sequential?.average_seconds)}</td><td>{best ? number(best.average_seconds) : 'N/A'}</td><td>{best ? `${number(best.speedup_vs_sequential, 4)}×` : 'N/A'}</td><td>{outputsMatch ? 'All match' : 'N/A'}</td></tr>
                })}
                {!sortedRuns.length && <tr><td colSpan={8}>{error ? 'Benchmark artifacts could not be loaded.' : 'No benchmark runs reported.'}</td></tr>}
              </tbody>
            </table>
          </div>
        </article>

        {selectedRun && (
          <>
            <article className="pdc-lab-schema-panel">
              <header><div><h3>M10 canonical stream schema</h3><span>Code-defined DataFrame structure · event_time is derived.</span></div><Table2 size={16} /></header>
              <div className="pdc-lab-schema-grid">{CANONICAL_SCHEMA.map((field) => <div key={field.field}><span>{field.field}</span><strong>{field.type}</strong></div>)}</div>
            </article>
            <details className="pdc-lab-more">
              <summary>Additional Spark evidence · lazy evaluation, shuffle, DAG and checkpoints</summary>
              <div className="pdc-lab-more-grid">
                <article><span>LAZY EVALUATION</span><h3>Actions trigger execution</h3><p>{lazy?.action_used_to_trigger_execution || 'The benchmark uses count/collect actions to trigger the logical plan.'}</p><small>{lazy?.logical_plan_file || 'Logical plan artifact not listed'}</small></article>
                <article><span>SHUFFLE</span><h3>Data exchange between partitions</h3><p>{shuffle?.operation || 'The benchmark source uses repartition and groupBy.'}</p><small>{shuffle ? `${number(shuffle.elapsed_seconds)} s · ${number(shuffle.output_groups, 0)} groups · ${number(shuffle.result_partitions, 0)} output partitions` : 'Shuffle measurements · N/A'}</small></article>
                <article><span>DAG · JOBS · STAGES · TASKS</span><h3>Observe execution, not estimates</h3><p>Live Spark UI counters appear in the runtime table. They are separate from completed benchmark measurements.</p><small>{telemetry.length ? `${reachableApps} UIs reachable` : 'No live UI snapshot'}</small></article>
                <article><span>CHECKPOINTS</span><h3>Recovery evidence has a defined limit</h3><p>M8, M10 and M11 configure checkpoints. A separate controlled file-source experiment tests restart progress.</p><small>That file-source experiment does not prove Kafka offset recovery or exactly-once SQLite writes.</small></article>
              </div>
            </details>
            {selectedRun.limitations?.length ? <details className="pdc-lab-limitations"><summary>Benchmark scope and limitations</summary><ul>{selectedRun.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}</ul></details> : null}
            <article className="pdc-lab-provenance">
              <header><div><span className="pdc-lab-kicker">SAVED ARTIFACT</span><h3>Selected run provenance</h3></div><span>{selectedRun.run_id}</span></header>
              <div className="pdc-lab-provenance-grid">
                <LabMetric label="Created (UTC)" value={timestamp(selectedRun.created_at_utc)} detail="Timestamp from saved artifact" />
                <LabMetric label="PySpark" value={selectedRun.environment?.pyspark || 'N/A'} detail={`Python ${selectedRun.environment?.python || 'not reported'}`} />
                <LabMetric label="Logical CPUs" value={number(selectedRun.environment?.cpu_logical_count, 0)} detail="Host count in saved artifact" />
                <LabMetric label="Peak process RSS" value={selectedRun.environment?.process_max_rss_mb_at_capture == null ? 'N/A' : `${number(selectedRun.environment.process_max_rss_mb_at_capture)} MB`} detail="Captured process peak" />
              </div>
            </article>
          </>
        )}
          </div>
        </details>
      </section>

      <footer className="pdc-lab-footer">AirPulse Pakistan <span>·</span> PDC Performance Laboratory <span>·</span> Live telemetry + saved benchmark evidence</footer>
    </div>
  )
}
