import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Layers, FileText, Film, CheckCircle2, BarChart3 } from 'lucide-react'
import { api } from '../services/api'

function EmptyPhaseCard({
  icon: Icon,
  title,
  phase,
  description,
  count,
  actionLabel,
  actionTo,
}: {
  icon: typeof Layers
  title: string
  phase: string
  description: string
  count: number
  actionLabel?: string
  actionTo?: string
}) {
  return (
    <div className="space-y-5">
      <div>
        <div className="flex items-center gap-2">
          <h1 className="text-xl font-semibold tracking-tight text-zinc-100">{title}</h1>
          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/30">
            {phase}
          </span>
        </div>
        <p className="text-sm text-zinc-400 mt-0.5">{description}</p>
      </div>

      <div className="studio-card p-12 text-center">
        <Icon className="w-8 h-8 text-zinc-600 mx-auto mb-3" />
        <div className="text-sm font-medium text-zinc-200">
          {count === 0 ? 'No records in local SQLite yet' : `${count} record(s) found`}
        </div>
        <p className="text-xs text-zinc-500 max-w-md mx-auto mt-1.5">
          The SQLite schema and API read endpoints are live. Full interactive workflows for this module unlock in{' '}
          {phase} so we can prove the first real 1080×1920 MP4 render next.
        </p>
        {actionLabel && actionTo && (
          <Link to={actionTo} className="studio-btn-secondary inline-block mt-4 text-xs">
            {actionLabel}
          </Link>
        )}
      </div>
    </div>
  )
}

export function BatchesPage() {
  const { data = [] } = useQuery({ queryKey: ['batches'], queryFn: api.getBatches })
  return (
    <EmptyPhaseCard
      icon={Layers}
      title="Batch Production"
      phase="PHASE 3"
      description="Create multi-topic production batches with configurable concurrency, pause/resume, and per-job retries."
      count={data.length}
      actionLabel="Prepare Topics First →"
      actionTo="/topics"
    />
  )
}

export function ScriptsPage() {
  const { data = [] } = useQuery({ queryKey: ['scripts'], queryFn: api.getScripts })
  return (
    <EmptyPhaseCard
      icon={FileText}
      title="Script Studio"
      phase="PHASE 2"
      description="Structured documentary script editor (Hook, Intro, Main Explanation, Facts, Conclusion, CTA) with scene planning."
      count={data.length}
      actionLabel="Manage Topics →"
      actionTo="/topics"
    />
  )
}

export function AssetsPage() {
  const { data = [] } = useQuery({ queryKey: ['assets'], queryFn: api.getAssets })
  return (
    <EmptyPhaseCard
      icon={Film}
      title="Asset Library & Licence Register"
      phase="PHASE 2"
      description="Every downloaded or imported clip requires a recorded source URL, creator, and licence reference."
      count={data.length}
      actionLabel="Configure Optional Stock API Keys →"
      actionTo="/settings"
    />
  )
}

export function ApprovalsPage() {
  const { data = [] } = useQuery({ queryKey: ['videos'], queryFn: api.getVideos })
  return (
    <EmptyPhaseCard
      icon={CheckCircle2}
      title="Approval Studio"
      phase="PHASE 4"
      description="Preview rendered 1080×1920 Shorts, verify quality checks and asset licences, approve, reject, or export for YouTube."
      count={data.length}
      actionLabel="Back to Dashboard →"
      actionTo="/"
    />
  )
}

export function AnalyticsPage() {
  const { data } = useQuery({ queryKey: ['analytics'], queryFn: api.getAnalytics })
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-zinc-100">Analytics</h1>
        <p className="text-sm text-zinc-400 mt-0.5">
          Future-ready YouTube performance tracking. Zero fabricated metrics.
        </p>
      </div>
      <div className="studio-card p-12 text-center">
        <BarChart3 className="w-8 h-8 text-zinc-600 mx-auto mb-3" />
        <div className="text-sm font-medium text-zinc-200">YouTube Data API Not Connected</div>
        <p className="text-xs text-zinc-500 max-w-md mx-auto mt-1.5">
          {data?.message ||
            'Videos are exported locally as MP4 + metadata for manual upload via YouTube Studio.'}
        </p>
      </div>
    </div>
  )
}
