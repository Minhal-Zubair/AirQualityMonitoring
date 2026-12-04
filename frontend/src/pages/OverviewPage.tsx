import { ArrowUpRight, Cloud, Database, Wind } from 'lucide-react'
import MetricCard from '../components/MetricCard'
import StatusPill from '../components/StatusPill'

export default function OverviewPage() {
  return (
    <>
      <section className="page-heading">
        <div><div className="eyebrow">NATIONAL AIR QUALITY MONITOR</div><h1>Pakistan overview</h1><p className="page-subtitle">A unified view of air quality signals across monitored cities.</p></div>
        <div className="heading-meta"><StatusPill label="Frontend foundation" tone="good" /><span>Module 14 · UI foundation</span></div>
      </section>
      <section className="notice-panel" aria-label="Data connection notice">
        <div className="notice-icon"><Database size={19} /></div>
        <div><strong>Live data connection is not configured yet</strong><p>This is the frontend foundation. Metrics below are placeholders, not real air-quality readings. API integration and live data will be added in later modules.</p></div>
      </section>
      <section className="section-heading"><div><h2>National snapshot</h2><p>Dashboard components preview</p></div><span className="date-chip">Awaiting API data</span></section>
      <section className="metric-grid" aria-label="Metric card examples">
        <MetricCard label="Cities monitored" value="—" detail="Waiting for API data" icon="⌖" />
        <MetricCard label="Latest observations" value="—" detail="Waiting for API data" icon="◷" />
        <MetricCard label="Active alerts" value="—" detail="Waiting for API data" icon="!" />
        <MetricCard label="Data sources" value="—" detail="Waiting for API data" icon="◈" />
      </section>
      <section className="content-grid">
        <article className="panel map-preview">
          <div className="panel-heading"><div><h2>City coverage</h2><p>Geographic view will be connected in a later module.</p></div><MapLabel /></div>
          <div className="map-placeholder"><div className="map-grid-lines" /><div className="map-empty"><span className="map-symbol"><Wind size={25} /></span><strong>Pakistan map preview</strong><span>Map and city markers are not connected yet.</span></div><span className="map-caption">MAP VIEW · PLACEHOLDER</span></div>
        </article>
        <article className="panel activity-panel">
          <div className="panel-heading"><div><h2>System activity</h2><p>Connection status overview</p></div><span className="activity-icon"><Cloud size={18} /></span></div>
          <div className="activity-row"><span>REST API</span><StatusPill label="Not checked" /></div>
          <div className="activity-row"><span>WebSocket stream</span><StatusPill label="Not checked" /></div>
          <div className="activity-row"><span>Data freshness</span><StatusPill label="Unknown" /></div>
          <div className="activity-foot"><ArrowUpRight size={15} /> Status will be populated from backend health endpoints.</div>
        </article>
      </section>
      <footer className="page-footer">AirPulse Pakistan <span>·</span> Frontend foundation preview <span>·</span> No live readings displayed</footer>
    </>
  )
}

function MapLabel() {
  return <span className="map-label">MAP MODULE COMING LATER</span>
}
