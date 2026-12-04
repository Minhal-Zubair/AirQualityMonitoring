import { Activity, Bell, ChartNoAxesCombined, CircleHelp, LayoutDashboard, Map, Settings } from 'lucide-react'
import type { ReactNode } from 'react'
import Brand from '../components/Brand'
import StatusPill from '../components/StatusPill'

const navItems = [
  { label: 'Overview', icon: LayoutDashboard, active: true },
  { label: 'Live Map', icon: Map, active: false },
  { label: 'Analytics', icon: ChartNoAxesCombined, active: false },
  { label: 'Alerts', icon: Bell, active: false },
]

export default function DashboardLayout({ children }: { children: ReactNode }) {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Brand />
        <div className="workspace-label">WORKSPACE</div>
        <nav className="side-nav" aria-label="Main navigation">
          {navItems.map(({ label, icon: Icon, active }) => (
            <a key={label} className={`nav-link ${active ? 'active' : ''}`} href="#" aria-current={active ? 'page' : undefined} onClick={(event) => event.preventDefault()}>
              <Icon size={18} /><span>{label}</span>{label === 'Alerts' && <span className="nav-count">—</span>}
            </a>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <a className="nav-link" href="#" onClick={(event) => event.preventDefault()}><Settings size={18} /><span>Settings</span></a>
          <a className="nav-link" href="#" onClick={(event) => event.preventDefault()}><CircleHelp size={18} /><span>Help &amp; support</span></a>
          <div className="sidebar-footnote"><Activity size={14} /> Air quality intelligence</div>
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <div className="mobile-brand"><Brand /></div>
          <div className="breadcrumb">Pakistan <span>/</span> <strong>Overview</strong></div>
          <div className="topbar-right"><StatusPill label="API connection not checked" /><button className="icon-button" aria-label="Notifications"><Bell size={18} /></button><div className="avatar" aria-label="User profile">AP</div></div>
        </header>
        <div className="page-content">{children}</div>
      </main>
    </div>
  )
}
