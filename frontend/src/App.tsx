import { useState } from 'react'
import DashboardLayout from './layouts/DashboardLayout'
import OverviewPage from './pages/OverviewPage'
import CityMonitoringPage from './pages/CityMonitoringPage'
import AnalyticsPage from './pages/AnalyticsPage'
import HistoryPage from './pages/HistoryPage'
import AlertsPage from './pages/AlertsPage'
import SourcesPage from './pages/SourcesPage'
import './styles/m18.css'

export type DashboardPage = 'overview' | 'cities' | 'analytics' | 'history' | 'alerts' | 'sources'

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
            : <OverviewPage />

  return (
    <DashboardLayout activePage={page} onNavigate={setPage}>
      {content}
    </DashboardLayout>
  )
}
