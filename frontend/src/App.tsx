import { useState } from 'react'
import DashboardLayout from './layouts/DashboardLayout'
import OverviewPage from './pages/OverviewPage'
import CityMonitoringPage from './pages/CityMonitoringPage'
import AnalyticsPage from './pages/AnalyticsPage'

export type DashboardPage = 'overview' | 'cities' | 'analytics'

export default function App() {
  const [page, setPage] = useState<DashboardPage>('overview')
  const content = page === 'cities'
    ? <CityMonitoringPage />
    : page === 'analytics'
      ? <AnalyticsPage />
      : <OverviewPage />

  return (
    <DashboardLayout activePage={page} onNavigate={setPage}>
      {content}
    </DashboardLayout>
  )
}
