import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Settings2, Power, X } from 'lucide-react'
import { api } from '../services/api'
import type { ChannelSummary } from '../types/api'

const EDITING_STYLES = [
  'cinematic_documentary',
  'fast_paced_explainer',
  'minimal_educational',
  'data_driven',
  'historical',
]

const CAPTION_STYLES = [
  'clean_documentary',
  'bold_modern',
  'minimal_subtitles',
  'highlighted_keywords',
  'cinematic_subtitles',
  'single_word_impact',
]

export function ChannelsPage() {
  const qc = useQueryClient()
  const [editing, setEditing] = useState<ChannelSummary | null>(null)
  const [form, setForm] = useState<Partial<ChannelSummary>>({})

  const { data: channels = [], isLoading } = useQuery({
    queryKey: ['channels'],
    queryFn: api.getChannels,
  })

  const toggleMutation = useMutation({
    mutationFn: api.toggleChannel,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['channels'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  const saveMutation = useMutation({
    mutationFn: ({ id, body }: { id: number; body: Partial<ChannelSummary> }) => api.updateChannel(id, body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['channels'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
      setEditing(null)
    },
  })

  const openEdit = (ch: ChannelSummary) => {
    setEditing(ch)
    setForm({
      name: ch.name,
      category: ch.category,
      description: ch.description,
      accent_color: ch.accent_color,
      primary_font: ch.primary_font,
      editing_style: ch.editing_style,
      caption_style: ch.caption_style,
      transition_style: ch.transition_style,
      pacing: ch.pacing,
      music_preference: ch.music_preference,
      script_style: ch.script_style,
      weekly_target: ch.weekly_target,
    })
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-zinc-100">Channel Management</h1>
        <p className="text-sm text-zinc-400 mt-0.5">
          Five distinct YouTube channels, each with its own visual identity, pacing, script style, and production target.
        </p>
      </div>

      {isLoading ? (
        <div className="text-sm text-zinc-400">Loading channels…</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {channels.map((ch) => (
            <div
              key={ch.id}
              className={`studio-card p-5 flex flex-col justify-between gap-4 transition-opacity ${
                ch.is_enabled ? '' : 'opacity-65'
              }`}
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <span
                      className="w-3 h-3 rounded-full shrink-0"
                      style={{ backgroundColor: ch.accent_color }}
                    />
                    <div>
                      <h2 className="text-sm font-semibold text-zinc-100">{ch.name}</h2>
                      <div className="text-xs text-zinc-500">{ch.category}</div>
                    </div>
                  </div>
                  <span
                    className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                      ch.is_enabled
                        ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
                        : 'bg-zinc-800 text-zinc-400 border-zinc-700'
                    }`}
                  >
                    {ch.is_enabled ? 'ACTIVE' : 'PAUSED'}
                  </span>
                </div>

                <p className="text-xs text-zinc-400 mt-3 line-clamp-2">{ch.description}</p>

                <div className="mt-4 flex flex-wrap gap-1.5 text-[11px] font-mono">
                  <span className="px-2 py-0.5 rounded bg-[#0e1015] border border-[#252934] text-zinc-300">
                    {ch.editing_style.replace(/_/g, ' ')}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-[#0e1015] border border-[#252934] text-zinc-300">
                    {ch.caption_style?.replace(/_/g, ' ')}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-[#0e1015] border border-[#252934] text-zinc-400">
                    {ch.primary_font}
                  </span>
                </div>

                <div className="grid grid-cols-4 gap-2 mt-4 pt-4 border-t border-[#252934] text-center">
                  <div>
                    <div className="text-sm font-semibold text-zinc-100 tabular-nums">{ch.videos_produced}</div>
                    <div className="text-[10px] text-zinc-500">Produced</div>
                  </div>
                  <div>
                    <div className="text-sm font-semibold text-emerald-400 tabular-nums">{ch.videos_approved}</div>
                    <div className="text-[10px] text-zinc-500">Approved</div>
                  </div>
                  <div>
                    <div className="text-sm font-semibold text-amber-400 tabular-nums">{ch.videos_pending}</div>
                    <div className="text-[10px] text-zinc-500">Pending</div>
                  </div>
                  <div>
                    <div className="text-sm font-semibold text-zinc-200 tabular-nums">{ch.weekly_target}/w</div>
                    <div className="text-[10px] text-zinc-500">Target</div>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button onClick={() => openEdit(ch)} className="studio-btn-secondary flex-1 flex items-center justify-center gap-1.5 text-xs">
                  <Settings2 className="w-3.5 h-3.5" /> Edit Settings
                </button>
                <button
                  onClick={() => toggleMutation.mutate(ch.id)}
                  className="studio-btn-secondary px-3 flex items-center justify-center text-xs"
                  title={ch.is_enabled ? 'Disable channel' : 'Enable channel'}
                >
                  <Power className={`w-3.5 h-3.5 ${ch.is_enabled ? 'text-emerald-400' : 'text-zinc-500'}`} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Edit Drawer Modal */}
      {editing && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4">
          <div className="studio-card w-full max-w-xl max-h-[90vh] overflow-y-auto p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-semibold text-zinc-100">Edit Channel: {editing.name}</h3>
                <p className="text-xs text-zinc-500">Changes persist directly to SQLite.</p>
              </div>
              <button onClick={() => setEditing(null)} className="text-zinc-400 hover:text-zinc-100">
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Channel Name</label>
                <input
                  className="studio-input w-full"
                  value={form.name || ''}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                />
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Category</label>
                <input
                  className="studio-input w-full"
                  value={form.category || ''}
                  onChange={(e) => setForm({ ...form, category: e.target.value })}
                />
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Editing Style</label>
                <select
                  className="studio-input w-full"
                  value={form.editing_style || ''}
                  onChange={(e) => setForm({ ...form, editing_style: e.target.value })}
                >
                  {EDITING_STYLES.map((s) => (
                    <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Caption Style</label>
                <select
                  className="studio-input w-full"
                  value={form.caption_style || ''}
                  onChange={(e) => setForm({ ...form, caption_style: e.target.value })}
                >
                  {CAPTION_STYLES.map((s) => (
                    <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Accent Color</label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    className="h-9 w-12 rounded bg-transparent border border-[#252934] cursor-pointer"
                    value={form.accent_color || '#F59E0B'}
                    onChange={(e) => setForm({ ...form, accent_color: e.target.value })}
                  />
                  <input
                    className="studio-input flex-1 font-mono"
                    value={form.accent_color || ''}
                    onChange={(e) => setForm({ ...form, accent_color: e.target.value })}
                  />
                </div>
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Weekly Target</label>
                <input
                  type="number"
                  min={1}
                  max={50}
                  className="studio-input w-full"
                  value={form.weekly_target ?? 3}
                  onChange={(e) => setForm({ ...form, weekly_target: Number(e.target.value) })}
                />
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Primary Font</label>
                <input
                  className="studio-input w-full"
                  value={form.primary_font || ''}
                  onChange={(e) => setForm({ ...form, primary_font: e.target.value })}
                />
              </div>
              <div>
                <label className="text-xs text-zinc-400 block mb-1">Music Preference</label>
                <input
                  className="studio-input w-full"
                  value={form.music_preference || ''}
                  onChange={(e) => setForm({ ...form, music_preference: e.target.value })}
                />
              </div>
            </div>

            <div>
              <label className="text-xs text-zinc-400 block mb-1">Description</label>
              <textarea
                rows={2}
                className="studio-input w-full"
                value={form.description || ''}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
              />
            </div>

            <div>
              <label className="text-xs text-zinc-400 block mb-1">Script Style Guidelines</label>
              <textarea
                rows={2}
                className="studio-input w-full"
                value={form.script_style || ''}
                onChange={(e) => setForm({ ...form, script_style: e.target.value })}
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button onClick={() => setEditing(null)} className="studio-btn-secondary">Cancel</button>
              <button
                onClick={() => saveMutation.mutate({ id: editing.id, body: form })}
                disabled={saveMutation.isPending}
                className="studio-btn-primary"
              >
                {saveMutation.isPending ? 'Saving…' : 'Save Changes'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
