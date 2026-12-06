import { useEffect, useMemo } from 'react'
import { CircleMarker, MapContainer, Popup, TileLayer, ZoomControl, useMap } from 'react-leaflet'
import type { MapPoint } from '../api/client'

type Props = { points: MapPoint[]; loading: boolean; error: string | null }

type MapLocation = {
  key: string
  city: string
  latitude: number
  longitude: number
  records: MapPoint[]
}

const PAKISTAN_CENTER: [number, number] = [30.3753, 69.3451]

function MapBounds({ locations }: { locations: MapLocation[] }) {
  const map = useMap()

  useEffect(() => {
    if (locations.length === 1) {
      const location = locations[0]
      map.setView([location.latitude, location.longitude], 8, { animate: false })
    } else if (locations.length > 1) {
      map.fitBounds(
        locations.map((location) => [location.latitude, location.longitude]),
        { padding: [36, 36], maxZoom: 8, animate: false },
      )
    }
  }, [locations, map])

  return null
}

function formattedTimestamp(value?: string | null): string | null {
  if (!value) return null
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString()
}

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
  const locations = useMemo(() => {
    const grouped = new Map<string, MapLocation>()
    validPoints.forEach((point) => {
      const city = typeof point.city === 'string' ? point.city.trim() : ''
      const key = JSON.stringify([city, point.latitude, point.longitude])
      const location = grouped.get(key)
      if (location) {
        location.records.push(point)
      } else {
        grouped.set(key, {
          key,
          city,
          latitude: point.latitude,
          longitude: point.longitude,
          records: [point],
        })
      }
    })
    return [...grouped.values()]
  }, [validPoints])

  return (
    <section className="panel map-panel airpulse-map-panel">
      <div className="panel-heading">
        <div>
          <span className="section-kicker">OBSERVATION LOCATIONS</span>
          <h2>Geographic coverage</h2>
          <p>City locations from valid coordinates in stored API records</p>
        </div>
        <span className="map-label">{locations.length.toLocaleString()} LOCATIONS</span>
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
          <MapContainer
            className="airpulse-leaflet"
            center={PAKISTAN_CENTER}
            zoom={5}
            minZoom={3}
            maxZoom={13}
            scrollWheelZoom
            zoomControl={false}
          >
            <MapBounds locations={locations} />
            <ZoomControl position="bottomright" />
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
            {locations.map((location) => {
              const latestRecord = location.records.reduce((latest, current) => {
                const latestTime = Date.parse(latest.timestamp || '')
                const currentTime = Date.parse(current.timestamp || '')
                return Number.isFinite(currentTime) && (!Number.isFinite(latestTime) || currentTime > latestTime)
                  ? current
                  : latest
              }, location.records[0])
              return (
                <CircleMarker
                  key={location.key}
                  center={[location.latitude, location.longitude]}
                  radius={8}
                  pathOptions={{ color: '#e8fff9', weight: 2, fillColor: '#16b89a', fillOpacity: 0.92 }}
                >
                  <Popup className="airpulse-map-popup">
                    <div className="map-popup-content">
                      <span className="map-popup-kicker">STORED LOCATION</span>
                      <strong>{location.city || 'Unnamed location'}</strong>
                      <span className="map-popup-coordinates">
                        {location.latitude.toFixed(5)}, {location.longitude.toFixed(5)}
                      </span>
                      <span className="map-popup-record-count">
                        {location.records.length.toLocaleString()} returned record{location.records.length === 1 ? '' : 's'} at these coordinates
                      </span>
                      {formattedTimestamp(latestRecord?.timestamp) && (
                        <time dateTime={latestRecord.timestamp || undefined}>
                          Most recent record · {formattedTimestamp(latestRecord.timestamp)}
                        </time>
                      )}
                      {latestRecord?.record_id && (
                        <small>{location.records.length === 1 ? 'Record ID' : 'Example record ID'} · {latestRecord.record_id}</small>
                      )}
                    </div>
                  </Popup>
                </CircleMarker>
              )
            })}
          </MapContainer>
        </div>
      )}
      <div className="map-legend" aria-label="Map legend">
        <span className="map-legend-key"><i aria-hidden="true" /> API-provided location</span>
        <span>{locations.length.toLocaleString()} locations · {validPoints.length.toLocaleString()} returned records</span>
      </div>
      <div className="map-footnote">
        Markers combine records only when city and coordinates match exactly. Coordinates come from stored API records; map tiles require an internet connection.
      </div>
    </section>
  )
}
