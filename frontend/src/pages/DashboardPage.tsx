import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import {
  CheckCircle2,
  AlertTriangle,
  Film,
  Tv,
  Layers,
  Clock,
  XCircle,
  Activity,
  ArrowRight,
  Cpu,
} from 'lucide-react'
import { api } from '../services/api'

function StatCard({
  label,
  value,
  sub,
  accent = 'text-zinc-100',
}: {
  label: string
  value: number | string
  sub?: string
  accent?: string
}) {
  return (
    <div className="studio-card p-4">
      <div className="text-[11px] font-mono uppercase tracking-wider text-zinc-500">{label}</div>
      <div className={`text-2xl font-semibold mt-1.5 tabular-nums ${accent}`}>{value}</div>
      {sub && <div className="text-xs text-zinc-500 mt-1">{sub}</div>}
    </div>
  )
}

export function DashboardPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ['dashboard'],
    queryFn: api.getDashboard,
  })

  if (isLoading) {
    return <div className="text-sm text-zinc-400 py-10">Loading studio metrics from SQLite…</div>
  }

  if (error || !data) {
    return (
      <div className="studio-card p-6 border-red-500/40 bg-red-950/20">
        <div className="text-red-300 font-medium">Backend connection error</div>
        <div className="text-sm text-red-200/80 mt-1">
          {(error as Error)?.message || 'Could not reach the local FastAPI backend on port 8000.'}
        </div>
      </div>
    )
  }

  const { metrics, channels, recent_activity, environment } = data

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-zinc-100">Production Dashboard</h1>
          <p className="text-sm text-zinc-400 mt-0.5">
            Live local-first metrics from SQLite. Phase 1 Foundation active.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Link to="/topics" className="studio-btn-secondary flex items-center gap-1.5">
            Add Topic <ArrowRight className="w-3.5 h-3.5" />
          </Link>
          <Link to="/channels" className="studio-btn-primary flex items-center gap-1.5">
            Manage Channels
          </Link>
        </div>
      </div>

      {/* System readiness strip */}
      <div className="studio-card p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <Cpu className="w-4 h-4 text-amber-400" />
          <span className="text-xs font-mono uppercase tracking-wider text-zinc-400">Local Engine Readiness</span>
        </div>
        <div className="flex flex-wrap items-center gap-4 text-xs">
          <span className="flex items-center gap-1.5">
            {environment.ffmpeg.available ? (
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
            ) : (
              <XCircle className="w-3.5 h-3.5 text-red-400" />
            )}
            <span className="text-zinc-300">
              FFmpeg {environment.ffmpeg.available ? `(${environment.ffmpeg.source})` : 'Missing'}
            </span>
          </span>
          <span className="flex items-center gap-1.5">
            {environment.ffprobe.available ? (
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
            ) : (
              <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
            )}
            <span className="text-zinc-300">
              FFprobe {environment.ffprobe.available ? 'Ready' : 'Fallback Mode'}
            </span>
          </span>
          <span className="flex items-center gap-1.5">
            {environment.piper_tts.available ? (
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
            ) : environment.edge_tts.available ? (
              <CheckCircle2 className="w-3.5 h-3.5 text-sky-400" />
            ) : (
              <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
            )}
            <span className="text-zinc-300">
              TTS:{' '}
              {environment.piper_tts.available
                ? 'Piper Local'
                : environment.edge_tts.available
                  ? 'edge-tts + Manual Import'
                  : 'Manual Import Only'}
            </span>
          </span>
          <Link to="/settings" className="text-amber-400 hover:text-amber-300 font-medium">
            Details →
          </Link>
        </div>
      </div>

      {/* Primary KPI Grid — 100% real DB values */}
      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-3">
        <StatCard
          label="Channels"
          value={metrics.total_channels}
          sub={`${metrics.enabled_channels} enabled`}
        />
        <StatCard
          label="Videos Generated"
          value={metrics.total_videos}
          sub={`Target: ${metrics.monthly_production_target}/mo`}
        />
        <StatCard
          label="Awaiting Approval"
          value={metrics.awaiting_approval}
          accent={metrics.awaiting_approval > 0 ? 'text-amber-400' : 'text-zinc-100'}
        />
        <StatCard
          label="Approved"
          value={metrics.approved_videos}
          accent={metrics.approved_videos > 0 ? 'text-emerald-400' : 'text-zinc-100'}
        />
        <StatCard
          label="Rejected"
          value={metrics.rejected_videos}
          accent={metrics.rejected_videos > 0 ? 'text-rose-400' : 'text-zinc-100'}
        />
        <StatCard label="Rendering Now" value={metrics.rendering_videos} />
        <StatCard
          label="Failed Jobs"
          value={metrics.failed_jobs}
          accent={metrics.failed_jobs > 0 ? 'text-red-400' : 'text-zinc-100'}
        />
        <StatCard label="Production Batches" value={metrics.total_batches} />
        <StatCard
          label="Topics Queue"
          value={metrics.total_topics}
          sub={`${metrics.pending_topics} pending`}
        />
        <StatCard
          label="Library Assets"
          value={metrics.total_assets}
          sub={`${metrics.total_scripts} scripts`}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Five Channel Production Strip */}
        <div className="lg:col-span-2 studio-card p-5">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Tv className="w-4 h-4 text-zinc-400" />
              <h2 className="text-sm font-semibold text-zinc-100">Channel Production Overview</h2>
            </div>
            <Link to="/channels" className="text-xs text-amber-400 hover:text-amber-300">
              Configure all →
            </Link>
          </div>
          <div className="divide-y divide-[#252934]">
            {channels.map((ch) => (
              <div key={ch.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3 min-w-0">
                  <span
                    className="w-2.5 h-8 rounded-sm shrink-0"
                    style={{ backgroundColor: ch.accent_color }}
                  />
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-medium text-zinc-100 truncate">{ch.name}</span>
                      {!ch.is_enabled && (
                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-400">
                          PAUSED
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-zinc-500">
                      {ch.category} • Style: <span className="text-zinc-400">{ch.editing_style.replace(/_/g, ' ')}</span>
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-5 text-xs tabular-nums">
                  <div>
                    <div className="text-zinc-500">Topics</div>
                    <div className="font-medium text-zinc-200">{ch.topics_count}</div>
                  </div>
                  <div>
                    <div className="text-zinc-500">Produced</div>
                    <div className="font-medium text-zinc-200">{ch.videos_produced}</div>
                  </div>
                  <div>
                    <div className="text-zinc-500">Approved</div>
                    <div className="font-medium text-emerald-400">{ch.videos_approved}</div>
                  </div>
                  <div>
                    <div className="text-zinc-500">Target/wk</div>
                    <div className="font-medium text-amber-400">{ch.weekly_target}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Recent Activity */}
        <div className="studio-card p-5">
          <div className="flex items-center gap-2 mb-4">
            <Activity className="w-4 h-4 text-zinc-400" />
            <h2 className="text-sm font-semibold text-zinc-100">Recent Activity</h2>
          </div>
          {recent_activity.length === 0 ? (
            <div className="py-10 text-center">
              <Layers className="w-7 h-7 text-zinc-600 mx-auto mb-2" />
              <div className="text-sm text-zinc-400">No production activity yet</div>
              <p className="text-xs text-zinc-500 mt-1">
                Add your first topic in Topic Manager to begin building the queue.
              </p>
              <Link to="/topics" className="inline-block mt-3 text-xs text-amber-400 hover:text-amber-300">
                Open Topic Manager →
              </Link>
            </div>
          ) : (
            <div className="space-y-3">
              {recent_activity.map((item) => (
                <div
                  key={`${item.type}-${item.id}`}
                  className="p-2.5 rounded-lg bg-[#0e1015] border border-[#222631] flex items-start gap-2.5"
                >
                  <span className="mt-0.5 text-zinc-400">
                    {item.type === 'video' ? (
                      <Film className="w-3.5 h-3.5 text-amber-400" />
                    ) : (
                      <Clock className="w-3.5 h-3.5 text-sky-400" />
                    )}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="text-xs font-medium text-zinc-200 truncate">{item.title}</div>
                    <div className="text-[11px] text-zinc-500 mt-0.5">{item.subtitle}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
