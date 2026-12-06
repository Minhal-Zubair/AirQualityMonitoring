import { useState } from 'react'
import type { ReactNode } from 'react'
import DashboardLayout from './layouts/DashboardLayout'
import OverviewPage from './pages/OverviewPage'
import CityMonitoringPage from './pages/CityMonitoringPage'
import AnalyticsPage from './pages/AnalyticsPage'
import HistoryPage from './pages/HistoryPage'
import AlertsPage from './pages/AlertsPage'
import SourcesPage from './pages/SourcesPage'
import PdcPerformancePage from './pages/PdcPerformancePage'
import SystemHealthPage from './pages/SystemHealthPage'
import LiveMapPage from './pages/LiveMapPage'
import AboutProjectPage from './pages/AboutProjectPage'
import AlertNotificationMonitor from './components/AlertNotificationMonitor'
import { LiveUpdatesProvider } from './contexts/LiveUpdatesContext'
import './styles/m18.css'
import './styles/m20.css'
import './styles/theme.css'
import './styles/m21-overview-map.css'
import './styles/m20-pdc.css'

export type DashboardPage = 'overview' | 'map' | 'cities' | 'analytics' | 'history' | 'alerts' | 'sources' | 'pdc' | 'system' | 'about'

function renderPage(page: DashboardPage): ReactNode {
  switch (page) {
    case 'map': return <LiveMapPage />
    case 'cities': return <CityMonitoringPage />
    case 'analytics': return <AnalyticsPage />
    case 'history': return <HistoryPage />
    case 'alerts': return <AlertsPage />
    case 'sources': return <SourcesPage />
    case 'pdc': return <PdcPerformancePage />
    case 'system': return <SystemHealthPage />
    case 'about': return <AboutProjectPage />
    default: return <OverviewPage />
  }
}

export default function App() {
  const [page, setPage] = useState<DashboardPage>('overview')
  const content = renderPage(page)

  return (
    <LiveUpdatesProvider>
      <AlertNotificationMonitor />
      <DashboardLayout activePage={page} onNavigate={setPage}>
        {content}
      </DashboardLayout>
    </LiveUpdatesProvider>
  )
}
