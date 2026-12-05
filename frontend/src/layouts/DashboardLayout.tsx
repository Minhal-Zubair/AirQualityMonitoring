import {
  Activity, Bell, ChartNoAxesCombined, Database, History,
  LayoutDashboard, MapPinned, Wind, Gauge, HeartPulse,
} from 'lucide-react'
import type { ReactNode } from 'react'
import type { DashboardPage } from '../App'
import Brand from '../components/Brand'
import StatusPill from '../components/StatusPill'

type Props = {
  children: ReactNode
  activePage: DashboardPage
  onNavigate: (page: DashboardPage) => void
}

const navItems = [
  { label: 'Overview & Map', page: 'overview' as const, icon: LayoutDashboard },
  { label: 'City Monitoring', page: 'cities' as const, icon: MapPinned },
  { label: 'Air Quality Analytics', page: 'analytics' as const, icon: ChartNoAxesCombined },
  { label: 'Historical Trends', page: 'history' as const, icon: History },
  { label: 'Alerts & Events', page: 'alerts' as const, icon: Bell },
  { label: 'Data Sources', page: 'sources' as const, icon: Database },
  { label: 'PDC Performance', page: 'pdc' as const, icon: Gauge },
  { label: 'System Health', page: 'system' as const, icon: HeartPulse },
]

const pageTitles: Record<DashboardPage, string> = {
  overview: 'Overview & Map',
  cities: 'City Monitoring',
  analytics: 'Air Quality Analytics',
  history: 'Historical Trends',
  alerts: 'Alerts & Events',
  sources: 'Data Sources',
  pdc: 'PDC Performance',
  system: 'System Health',
}

export default function DashboardLayout({ children, activePage, onNavigate }: Props) {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Brand />
        <div className="workspace-label">AIR QUALITY WORKSPACE</div>
        <nav className="side-nav" aria-label="Main navigation">
          {navItems.map(({ label, page, icon: Icon }) => (
            <button
              key={page}
              type="button"
              className={`nav-link nav-button ${activePage === page ? 'active' : ''}`}
              aria-current={activePage === page ? 'page' : undefined}
              onClick={() => onNavigate(page)}
            >
              <Icon size={17} strokeWidth={2} />
              <span>{label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-footnote"><Activity size={14} /> Monitoring • Analytics • Spark</div>
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <div className="mobile-brand"><Brand /></div>
          <div className="breadcrumb">AIRPULSE <span>/</span> <strong>{pageTitles[activePage]}</strong></div>
          <div className="topbar-right">
            <StatusPill label="Data status shown on each page" />
            <span className="topbar-project"><Wind size={15} /> PAKISTAN AIR QUALITY</span>
          </div>
        </header>
        <nav className="mobile-nav" aria-label="Mobile navigation">
          {navItems.map(({ label, page, icon: Icon }) => (
            <button
              key={page}
              type="button"
              className={`mobile-nav-item ${activePage === page ? 'active' : ''}`}
              aria-current={activePage === page ? 'page' : undefined}
              onClick={() => onNavigate(page)}
              title={label}
            >
              <Icon size={17} />
              <span>{label.replace('Air Quality ', '').replace(' & Events', '')}</span>
            </button>
          ))}
        </nav>
        <div className="page-content">{children}</div>
      </main>
    </div>
  )
}
