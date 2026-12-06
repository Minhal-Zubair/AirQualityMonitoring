import { useEffect, useState } from 'react'
import {
  Activity, Bell, ChartNoAxesCombined, Database, History,
  LayoutDashboard, MapPinned, Wind, Gauge, HeartPulse, Info, Moon, Sun,
} from 'lucide-react'
import type { ReactNode } from 'react'
import type { DashboardPage } from '../App'
import Brand from '../components/Brand'
import StatusPill from '../components/StatusPill'
import { useLiveUpdates } from '../contexts/LiveUpdatesContext'

type Props = {
  children: ReactNode
  activePage: DashboardPage
  onNavigate: (page: DashboardPage) => void
}

type Theme = 'dark' | 'light'
const THEME_STORAGE_KEY = 'airpulse-theme'

const navItems = [
  { label: 'Overview', page: 'overview' as const, icon: LayoutDashboard },
  { label: 'Observation Map', page: 'map' as const, icon: MapPinned },
  { label: 'City Monitoring', page: 'cities' as const, icon: MapPinned },
  { label: 'Air Quality Analytics', page: 'analytics' as const, icon: ChartNoAxesCombined },
  { label: 'Historical Trends', page: 'history' as const, icon: History },
  { label: 'Alerts & Events', page: 'alerts' as const, icon: Bell },
  { label: 'Data Sources', page: 'sources' as const, icon: Database },
  { label: 'PDC Performance', page: 'pdc' as const, icon: Gauge },
  { label: 'System Health', page: 'system' as const, icon: HeartPulse },
  { label: 'About Project', page: 'about' as const, icon: Info },
]

const pageTitles: Record<DashboardPage, string> = {
  overview: 'Overview',
  map: 'Observation Map',
  cities: 'City Monitoring',
  analytics: 'Air Quality Analytics',
  history: 'Historical Trends',
  alerts: 'Alerts & Events',
  sources: 'Data Sources',
  pdc: 'PDC Performance',
  system: 'System Health',
  about: 'About Project',
}

export default function DashboardLayout({ children, activePage, onNavigate }: Props) {
  const { connectionStatus, databaseStatus } = useLiveUpdates()
  const [theme, setTheme] = useState<Theme>(() => (
    window.localStorage.getItem(THEME_STORAGE_KEY) === 'light' ? 'light' : 'dark'
  ))
  const liveLabel = connectionStatus === 'connected'
    ? databaseStatus === 'unavailable' ? 'WebSocket · database unavailable' : 'WebSocket connected'
    : connectionStatus === 'connecting' ? 'Connecting to WebSocket' : 'Reconnecting · REST fallback'
  const liveTone = connectionStatus === 'connected' && databaseStatus !== 'unavailable'
    ? 'good'
    : connectionStatus === 'reconnecting' || databaseStatus === 'unavailable' ? 'warning' : 'neutral'

  useEffect(() => {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme)
  }, [theme])

  return (
    <div className="app-shell" data-theme={theme}>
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
              aria-label={label}
              title={label}
              onClick={() => onNavigate(page)}
            >
              <Icon size={17} strokeWidth={2} />
              <span className="nav-label">{label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-footnote" aria-label="Monitoring, analytics, and Spark">
            <Activity size={14} aria-hidden="true" />
            <span className="sidebar-footnote-label">Monitoring · Analytics · Spark</span>
          </div>
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <div className="mobile-brand"><Brand /></div>
          <div className="breadcrumb">AIRPULSE <span>/</span> <strong>{pageTitles[activePage]}</strong></div>
          <div className="topbar-right">
            <StatusPill label={liveLabel} tone={liveTone} />
            <button
              type="button"
              className="theme-toggle"
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
              aria-pressed={theme === 'dark'}
              title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
              onClick={() => setTheme((current) => current === 'dark' ? 'light' : 'dark')}
            >
              {theme === 'dark' ? <Sun size={16} aria-hidden="true" /> : <Moon size={16} aria-hidden="true" />}
              <span className="theme-toggle-label">{theme === 'dark' ? 'Dark' : 'Light'}</span>
            </button>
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
              aria-label={label}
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
