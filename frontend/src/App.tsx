import { Routes, Route } from 'react-router-dom'
import { StudioLayout } from './layouts/StudioLayout'
import { DashboardPage } from './pages/DashboardPage'
import { ChannelsPage } from './pages/ChannelsPage'
import { TopicsPage } from './pages/TopicsPage'
import { ScriptsPage } from './pages/ScriptsPage'
import { AssetsPage } from './pages/AssetsPage'
import { BatchesPage } from './pages/BatchesPage'
import { ApprovalsPage } from './pages/ApprovalsPage'
import { SettingsPage } from './pages/SettingsPage'
import { AnalyticsPage } from './pages/PhaseReadyPages'

export default function App() {
  return (
    <Routes>
      <Route element={<StudioLayout />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/channels" element={<ChannelsPage />} />
        <Route path="/topics" element={<TopicsPage />} />
        <Route path="/batches" element={<BatchesPage />} />
        <Route path="/scripts" element={<ScriptsPage />} />
        <Route path="/assets" element={<AssetsPage />} />
        <Route path="/approvals" element={<ApprovalsPage />} />
        <Route path="/analytics" element={<AnalyticsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  )
}
