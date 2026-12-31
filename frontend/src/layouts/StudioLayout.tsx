import { NavLink, Outlet } from 'react-router-dom'
import {
  LayoutDashboard,
  Tv,
  Lightbulb,
  Layers,
  FileText,
  Film,
  CheckCircle2,
  BarChart3,
  Settings,
  Clapperboard,
} from 'lucide-react'

const navItems = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/channels', label: 'Channels', icon: Tv },
  { to: '/topics', label: 'Topic Manager', icon: Lightbulb },
  { to: '/scripts', label: 'Script Studio', icon: FileText },
  { to: '/assets', label: 'Asset Library', icon: Film },
  { to: '/approvals', label: 'Render & Approval', icon: CheckCircle2 },
  { to: '/batches', label: 'Batch Production', icon: Layers },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export function StudioLayout() {
  return (
    <div className="min-h-screen flex bg-[#0c0d10] text-zinc-100">
      <aside className="w-60 shrink-0 border-r border-[#252934] bg-[#101217] flex flex-col">
        <div className="px-5 py-4 border-b border-[#252934] flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-amber-500/15 border border-amber-500/40 flex items-center justify-center text-amber-400">
            <Clapperboard className="w-4 h-4" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-wide text-zinc-100">SHORTS FACTORY</div>
            <div className="text-[11px] font-mono text-zinc-500">LOCAL STUDIO • v0.2</div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex items-center justify-between px-3 py-2 rounded-lg text-sm transition-colors ${
                    isActive
                      ? 'bg-amber-500/15 text-amber-300 border border-amber-500/30 font-medium'
                      : 'text-zinc-400 hover:text-zinc-100 hover:bg-[#181b22] border border-transparent'
                  }`
                }
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="w-4 h-4" />
                  <span>{item.label}</span>
                </span>
              </NavLink>
            )
          })}
        </nav>

        <div className="p-4 border-t border-[#252934]">
          <div className="rounded-lg bg-[#151821] border border-[#252934] p-3">
            <div className="text-[11px] font-mono uppercase tracking-wider text-zinc-500">Mode</div>
            <div className="text-xs text-zinc-200 mt-1 flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-400" />
              Zero-Budget Local-First
            </div>
            <div className="text-[11px] text-zinc-500 mt-1">FFmpeg + Local Studio</div>
          </div>
        </div>
      </aside>

      <main className="flex-1 min-w-0 overflow-y-auto">
        <div className="max-w-7xl mx-auto px-6 py-6">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
