import { useState } from 'react'
import DashboardLayout from './layouts/DashboardLayout'
import OverviewPage from './pages/OverviewPage'
import CityMonitoringPage from './pages/CityMonitoringPage'
import AnalyticsPage from './pages/AnalyticsPage'
import HistoryPage from './pages/HistoryPage'
import AlertsPage from './pages/AlertsPage'
import SourcesPage from './pages/SourcesPage'
import PdcPerformancePage from './pages/PdcPerformancePage'
import SystemHealthPage from './pages/SystemHealthPage'
import AlertNotificationMonitor from './components/AlertNotificationMonitor'
import './styles/m18.css'
import './styles/m20.css'

export type DashboardPage = 'overview' | 'cities' | 'analytics' | 'history' | 'alerts' | 'sources' | 'pdc' | 'system'

export default function App() {
  const [page, setPage] = useState<DashboardPage>('overview')
  const content = page === 'cities'
    ? <CityMonitoringPage />
    : page === 'analytics'
      ? <AnalyticsPage />
      : page === 'history'
        ? <HistoryPage />
        : page === 'alerts'
          ? <AlertsPage />
          : page === 'sources'
            ? <SourcesPage />
            : page === 'pdc'
              ? <PdcPerformancePage />
              : page === 'system'
                ? <SystemHealthPage />
                : <OverviewPage />

  return (
    <>
      <AlertNotificationMonitor />
      <DashboardLayout activePage={page} onNavigate={setPage}>
      {content}
      </DashboardLayout>
    </>
  )
}
