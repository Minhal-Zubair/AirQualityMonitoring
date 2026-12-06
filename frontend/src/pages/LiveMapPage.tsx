import { useCallback, useEffect, useState } from 'react'
import { MapPinned, RefreshCw } from 'lucide-react'
import MapPanel from '../components/MapPanel'
import StatusPill from '../components/StatusPill'
import { api, type MapPoint } from '../api/client'
import { useLiveUpdates } from '../contexts/LiveUpdatesContext'

export default function LiveMapPage() {
  const { revision } = useLiveUpdates()
  const [points, setPoints] = useState<MapPoint[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async (signal?: AbortSignal) => {
    setLoading(true)
    setError(null)
    try {
      const result = await api.map(signal)
      setPoints(result.items || [])
    } catch (reason) {
      if (!signal?.aborted) {
        setError(reason instanceof Error ? reason.message : 'Unable to load mapped observations.')
      }
    } finally {
      if (!signal?.aborted) setLoading(false)
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    void refresh(controller.signal)
    return () => controller.abort()
  }, [refresh, revision])

  return <>
    <section className="page-heading">
      <div>
        <div className="eyebrow">GEOGRAPHIC OBSERVATIONS</div>
        <h1>Observation map</h1>
        <p className="page-subtitle">Explore stored observation locations. Markers appear only where the API returned valid coordinates.</p>
      </div>
      <div className="heading-meta">
        <StatusPill label={error ? 'Map data unavailable' : loading ? 'Loading locations' : `${points.length.toLocaleString()} location records returned`} tone={error ? 'warning' : loading || !points.length ? 'neutral' : 'good'} />
        <button className="refresh-button" type="button" onClick={() => void refresh()} disabled={loading}>
          <RefreshCw size={14} /> Refresh map
        </button>
      </div>
    </section>
    <div className="live-map-page">
      <MapPanel points={points} loading={loading} error={error} />
    </div>
    <section className="m20-provenance-note">
      <strong>Location and source note</strong>
      <p>Markers are drawn only from coordinates present in stored API records. Open-Meteo data in this project is modelled, not a ground-sensor reading; check Data Sources for its classification and collection status.</p>
    </section>
    <footer className="page-footer">AirPulse Pakistan <span>·</span> Observation Map <span>·</span> <MapPinned size={12} /> Stored coordinates only</footer>
  </>
}
