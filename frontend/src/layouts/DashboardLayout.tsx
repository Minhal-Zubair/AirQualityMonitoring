import { Activity, Bell, ChartNoAxesCombined, CircleHelp, Database, History, LayoutDashboard, MapPinned, Settings, Wind, Gauge, HeartPulse } from 'lucide-react'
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
  { label: 'Alerts', page: 'alerts' as const, icon: Bell },
  { label: 'Data Sources', page: 'sources' as const, icon: Database },
  { label: 'PDC Performance', page: 'pdc' as const, icon: Gauge },
  { label: 'System Health', page: 'system' as const, icon: HeartPulse },
]

const pageTitles: Record<DashboardPage, string> = {
  overview: 'Overview',
  cities: 'City Monitoring',
  analytics: 'Air Quality Analytics',
  history: 'Historical Trends',
  alerts: 'Alerts',
  sources: 'Data Sources',
  pdc: 'PDC Performance',
  system: 'System Health',
}

export default function DashboardLayout({ children, activePage, onNavigate }: Props) {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Brand />
        <div className="workspace-label">WORKSPACE</div>
        <nav className="side-nav" aria-label="Main navigation">
          {navItems.map(({ label, page, icon: Icon }) => (
            <button
              key={page}
              type="button"
              className={`nav-link nav-button ${activePage === page ? 'active' : ''}`}
              aria-current={activePage === page ? 'page' : undefined}
              onClick={() => onNavigate(page)}
            >
              <Icon size={18} /><span>{label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="nav-link nav-link-muted"><Settings size={18} /><span>Settings</span></div>
          <div className="nav-link nav-link-muted"><CircleHelp size={18} /><span>Help &amp; support</span></div>
          <div className="sidebar-footnote"><Activity size={14} /> Air quality intelligence</div>
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <div className="mobile-brand"><Brand /></div>
          <div className="breadcrumb">Pakistan <span>/</span> <strong>{pageTitles[activePage]}</strong></div>
          <div className="topbar-right"><StatusPill label="API status shown per page" /><span className="topbar-project"><Wind size={15} /> AIRPULSE</span></div>
        </header>
        <div className="page-content">{children}</div>
      </main>
    </div>
  )
}
