import { useMemo } from 'react'
import { CircleMarker, MapContainer, Popup, TileLayer, ZoomControl } from 'react-leaflet'
import type { MapPoint } from '../api/client'

type Props = { points: MapPoint[]; loading: boolean; error: string | null }

const PAKISTAN_CENTER: [number, number] = [30.3753, 69.3451]

export default function MapPanel({ points, loading, error }: Props) {
  const validPoints = useMemo(
    () => points.filter((point) =>
      Number.isFinite(point.latitude) &&
      Number.isFinite(point.longitude) &&
      point.latitude >= -90 && point.latitude <= 90 &&
      point.longitude >= -180 && point.longitude <= 180
    ),
    [points],
  )

  return (
    <section className="panel map-panel">
      <div className="panel-heading">
        <div>
          <h2>Geographic coverage</h2>
          <p>Stored observations with valid coordinates only</p>
        </div>
        <span className="map-label">{validPoints.length} MAP POINTS</span>
      </div>
      {error ? (
        <div className="map-state map-state-error" role="alert">
          <strong>Map data unavailable</strong><span>{error}</span>
        </div>
      ) : loading ? (
        <div className="map-state" aria-live="polite">Loading map locations…</div>
      ) : validPoints.length === 0 ? (
        <div className="map-state">
          <strong>No mapped observations yet</strong>
          <span>The API did not return stored records with valid latitude and longitude.</span>
        </div>
      ) : (
        <div className="leaflet-frame">
          <MapContainer center={PAKISTAN_CENTER} zoom={5} minZoom={3} maxZoom={13} scrollWheelZoom zoomControl={false}>
            <ZoomControl position="bottomright" />
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
            {validPoints.map((point, index) => (
              <CircleMarker
                key={point.record_id || `${point.latitude}-${point.longitude}-${index}`}
                center={[point.latitude, point.longitude]}
                radius={7}
                pathOptions={{ color: '#087f70', weight: 2, fillColor: '#16b89a', fillOpacity: 0.82 }}
              >
                <Popup>
                  <strong>{point.city || 'Unknown city'}</strong>
                  <br />
                  <span>{point.latitude.toFixed(4)}, {point.longitude.toFixed(4)}</span>
                  {point.timestamp && <><br /><span>{point.timestamp}</span></>}
                  {point.record_id && <><br /><small>Record: {point.record_id}</small></>}
                </Popup>
              </CircleMarker>
            ))}
          </MapContainer>
        </div>
      )}
      <div className="map-footnote">Map tiles require an internet connection. Marker locations come from stored API records.</div>
    </section>
  )
}
