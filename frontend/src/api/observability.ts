import { getApiBase } from './client'

export type BenchmarkPartition = {
  partitions: number
  average_seconds: number
  throughput_rows_per_second: number
  speedup_vs_sequential: number
  parallel_efficiency_two_local_workers?: number
  output_matches_sequential?: boolean
}

export type BenchmarkRun = {
  run_id: string
  created_at_utc?: string
  data_classification?: string
  artifact_file?: string
  dataset?: { rows?: number; cities?: number; pollutants?: number }
  methodology?: {
    trials?: number
    spark_master?: string
    spark_startup_and_warmup_seconds?: number
    equivalent_operation?: string
    local_worker_count_for_efficiency?: number
    partition_sweep?: number[]
  }
  environment?: { python?: string; pyspark?: string; spark_master?: string; cpu_logical_count?: number; process_max_rss_mb_at_capture?: number }
  sequential?: { average_seconds?: number; throughput_rows_per_second?: number }
  spark_dataframe_partitions?: BenchmarkPartition[]
  concept_experiments?: {
    rdd?: { elapsed_seconds?: number; output_matches_sequential?: boolean; transformations?: string[]; action?: string }
    spark_sql?: { elapsed_seconds?: number; output_matches_sequential?: boolean }
    cache?: { storage_level?: string; trials?: number; no_cache_average_seconds?: number; cached_average_seconds?: number }
    shuffle?: { elapsed_seconds?: number; output_groups?: number; result_partitions?: number; operation?: string }
    lazy_evaluation?: { logical_plan_file?: string; action_used_to_trigger_execution?: string }
    dag_stage_task_evidence?: { spark_ui_url_when_enabled?: string; note?: string }
  }
  limitations?: string[]
}

export type PdcResponse = {
  benchmark_artifacts_available: boolean
  items: BenchmarkRun[]
  latest_run_id?: string | null
  note?: string
}
export type ComponentStatus = 'available' | 'unavailable' | 'degraded' | 'unknown' | string
export type SystemDetail = { status?: ComponentStatus; basis?: string; metrics?: Record<string, unknown> }
export type SystemResponse = {
  components: Record<string, ComponentStatus>
  details?: Record<string, SystemDetail>
  observed_at_utc?: string
  note?: string
}

export type SparkTelemetryItem = {
  key: string
  name: string
  port: number
  ui: {
    available: boolean
    active?: boolean
    note?: string
    application?: { id?: string; name?: string }
    jobs?: { total?: number; running?: number; succeeded?: number; failed?: number }
    stages?: { total?: number; active?: number; complete?: number; failed?: number }
    tasks?: { total?: number; completed?: number; active?: number }
    executors?: number
  }
  streaming: {
    available: boolean
    stale?: boolean
    batch_fresh?: boolean
    note?: string
    batch_id?: number
    timestamp?: string
    last_batch_id?: number
    last_batch_timestamp?: string
    last_observed_at_utc?: string
    age_seconds?: number
    batch_age_seconds?: number
    num_input_rows?: number
    input_rows_per_second?: number
    processed_rows_per_second?: number
    trigger_execution_ms?: number
    add_batch_ms?: number
  }
  query_status?: string
}
export type SparkTelemetryResponse = { observed_at_utc: string; items: SparkTelemetryItem[]; note?: string }

async function request<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${getApiBase()}${path}`, { method: 'GET', headers: { Accept: 'application/json' }, signal })
  if (!response.ok) {
    let message = `${response.status} ${response.statusText}`
    try {
      const body = await response.json()
      if (typeof body.detail === 'string') message = body.detail
      else if (body.detail?.message) message = body.detail.message
    } catch { /* Keep HTTP status. */ }
    throw new Error(message)
  }
  return response.json() as Promise<T>
}

export const observabilityApi = {
  pdc: (signal?: AbortSignal) => request<PdcResponse>('/pdc', signal),
  system: (signal?: AbortSignal) => request<SystemResponse>('/system', signal),
  sparkTelemetry: (signal?: AbortSignal) => request<SparkTelemetryResponse>('/spark-telemetry', signal),
}
