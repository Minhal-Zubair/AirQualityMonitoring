const DEFAULT_API_BASE = import.meta.env.DEV ? '/api/v1' : 'http://localhost:8000/api/v1'
const API_BASE = (import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE).replace(/\/$/, '')

export type OverviewResponse = {
  database: string
  record_count: number
  cities: string[]
  pollutants: string[]
  latest_observation_at_utc?: string | null
  latest_fetched_at_utc?: string | null
  latest_persisted_at_utc?: string | null
  latest_provider?: string | null
  latest_data_type?: string | null
  data_source?: string
  note?: string | null
}

export type SystemResponse = {
  components: {
    api: string
    database: string
    kafka: string
    spark: string
    collector: string
    websocket: string
  }
  details?: Record<string, { status?: string; basis?: string; metrics?: Record<string, unknown> }>
  observed_at_utc?: string
  note?: string
}

export type HealthResponse = {
  status: string
  database: string
  timestamp_utc?: string
}

export type MapPoint = {
  city?: string | null
  latitude: number
  longitude: number
  record_id?: string | null
  timestamp?: string | null
}

export type ApiRecord = Record<string, unknown> & {
  city?: string
  pollutant?: string
  value?: number | string
  unit?: string
  event_time?: string
  timestamp?: string
  ingested_at_utc?: string
  stored_at_utc?: string
  record_id?: string
  source_type?: string
  data_type?: string
  payload?: Record<string, unknown> | string
}

export type ListResponse<T> = {
  items: T[]
  count?: number
  pagination?: { limit: number; offset: number; returned: number; total: number }
  note?: string
}

export type AnalyticsResponse = {
  records_sampled: number
  records_by_pollutant: Record<string, number>
  note?: string
}

export type SourceLogItem = {
  id: number
  provider: string
  started_at_utc: string
  completed_at_utc: string
  status: 'success' | 'partial' | 'failed'
  requests_made: number
  records_collected: number
  kafka_acknowledged: number
  warnings_count: number
  errors_count: number
  interval_seconds: number
  cities: string[]
  message?: string | null
  details?: { warnings?: string[]; errors?: string[] }
}

export type SourcesResponse = {
  available: boolean
  items: SourceLogItem[]
  summary?: {
    table_available: boolean
    total_cycles: number
    successful_cycles: number
    partial_cycles: number
    failed_cycles: number
    records_collected: number
    kafka_acknowledged: number
    last_success_at_utc?: string | null
  }
  provider?: string
  provider_label?: string
  configured_interval_seconds?: number
  note?: string | null
}

function localDateBoundaryToUtc(date: string, endOfDay: boolean): string {
  const time = endOfDay ? '23:59:59.999' : '00:00:00.000'
  const boundary = new Date(`${date}T${time}`)
  if (Number.isNaN(boundary.getTime())) {
    throw new Error(`Invalid calendar date: ${date}`)
  }
  return boundary.toISOString()
}

async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  })
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`
    try {
      const body = await response.json()
      if (typeof body.detail === 'string') detail = body.detail
      else if (body.detail?.message) detail = body.detail.message
    } catch {
      // Keep the HTTP status message when the response is not JSON.
    }
    throw new Error(detail)
  }
  return response.json() as Promise<T>
}

export const api = {
  health: (signal?: AbortSignal) => get<HealthResponse>('/health', signal),
  system: (signal?: AbortSignal) => get<SystemResponse>('/system', signal),
  overview: (signal?: AbortSignal) => get<OverviewResponse>('/overview', signal),
  cities: (signal?: AbortSignal) => get<{ items: { name: string }[]; count: number }>('/cities', signal),
  latest: (city: string, pollutant: string, signal?: AbortSignal, limit = 12, topic?: string) => {
    const params = new URLSearchParams({ limit: String(limit), offset: '0' })
    if (city) params.set('city', city)
    if (pollutant) params.set('pollutant', pollutant)
    if (topic) params.set('topic', topic)
    return get<ListResponse<ApiRecord>>(`/latest?${params.toString()}`, signal)
  },
  cityLatest: (city: string, signal?: AbortSignal) => {
    const params = new URLSearchParams({ limit: '1', offset: '0', city, topic: 'air-quality-processed' })
    return get<ListResponse<ApiRecord>>(`/latest?${params.toString()}`, signal)
  },
  map: (signal?: AbortSignal) => get<ListResponse<MapPoint>>('/map?limit=500', signal),
  analytics: (signal?: AbortSignal) => get<AnalyticsResponse>('/analytics', signal),
  history: (filters: { city?: string; pollutant?: string; start?: string; end?: string }, offset = 0, limit = 25, signal?: AbortSignal) => {
    const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
    if (filters.city) params.set('city', filters.city)
    if (filters.pollutant) params.set('pollutant', filters.pollutant)
    if (filters.start) params.set('start', localDateBoundaryToUtc(filters.start, false))
    if (filters.end) params.set('end', localDateBoundaryToUtc(filters.end, true))
    params.set('topic', 'air-quality-processed')
    return get<ListResponse<ApiRecord>>(`/history?${params.toString()}`, signal)
  },
  alerts: (offset = 0, limit = 25, signal?: AbortSignal) => {
    const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
    return get<ListResponse<ApiRecord>>(`/alerts?${params.toString()}`, signal)
  },
  sources: (signal?: AbortSignal) => get<SourcesResponse>('/sources', signal),
}

export function getApiBase() {
  return API_BASE
}

export function getWebSocketUrl() {
  const apiUrl = new URL(API_BASE, window.location.origin)
  const url = new URL('/ws/v1/stream', apiUrl)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  return url.toString()
}
