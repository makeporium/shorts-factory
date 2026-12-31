import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Upload, Trash2, Search, ListPlus } from 'lucide-react'
import { api } from '../services/api'
import type { Topic } from '../types/api'

const STATUSES = ['pending', 'researched', 'scripted', 'completed', 'rejected'] as const

const statusBadge: Record<string, string> = {
  pending: 'bg-zinc-800 text-zinc-300 border-zinc-700',
  researched: 'bg-sky-500/10 text-sky-300 border-sky-500/30',
  scripted: 'bg-amber-500/10 text-amber-300 border-amber-500/30',
  completed: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30',
  rejected: 'bg-rose-500/10 text-rose-300 border-rose-500/30',
}

export function TopicsPage() {
  const qc = useQueryClient()
  const fileRef = useRef<HTMLInputElement>(null)

  const [filterChannel, setFilterChannel] = useState<number | undefined>(undefined)
  const [filterStatus, setFilterStatus] = useState<string>('all')
  const [search, setSearch] = useState('')

  const [channelId, setChannelId] = useState<number>(1)
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [notes, setNotes] = useState('')
  const [bulkText, setBulkText] = useState('')
  const [showBulk, setShowBulk] = useState(false)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const { data: channels = [] } = useQuery({ queryKey: ['channels'], queryFn: api.getChannels })
  const { data: topics = [], isLoading } = useQuery({
    queryKey: ['topics', filterChannel, filterStatus, search],
    queryFn: () => api.getTopics({ channel_id: filterChannel, status: filterStatus, search }),
  })

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['topics'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
    qc.invalidateQueries({ queryKey: ['channels'] })
  }

  const addMutation = useMutation({
    mutationFn: api.createTopic,
    onSuccess: (t) => {
      setTitle('')
      setDescription('')
      setNotes('')
      setFeedback({ type: 'ok', text: `Added "${t.title}".` })
      refresh()
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const bulkMutation = useMutation({
    mutationFn: api.createTopicsBulk,
    onSuccess: (res) => {
      setBulkText('')
      setShowBulk(false)
      const dupText =
        res.skipped_duplicates.length > 0 ? ` Skipped ${res.skipped_duplicates.length} duplicate(s).` : ''
      setFeedback({ type: 'ok', text: `Added ${res.created_count} topics.${dupText}` })
      refresh()
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const csvMutation = useMutation({
    mutationFn: ({ cid, file }: { cid: number; file: File }) => api.importTopicsCsv(cid, file),
    onSuccess: (res) => {
      const dupText =
        res.skipped_duplicates.length > 0 ? ` Skipped ${res.skipped_duplicates.length} duplicate(s).` : ''
      setFeedback({ type: 'ok', text: `Imported ${res.created_count} topic(s) from ${res.filename}.${dupText}` })
      refresh()
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: Topic['status'] }) => api.updateTopic(id, { status }),
    onSuccess: refresh,
  })

  const deleteMutation = useMutation({
    mutationFn: api.deleteTopic,
    onSuccess: refresh,
  })

  const selectedChannelId = channels.some((c) => c.id === channelId) ? channelId : channels[0]?.id || 1

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-zinc-100">Topic Manager</h1>
          <p className="text-sm text-zinc-400 mt-0.5">
            Queue video ideas manually, in bulk, or via CSV. Duplicate titles per channel are blocked automatically.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => setShowBulk(!showBulk)} className="studio-btn-secondary flex items-center gap-1.5 text-xs">
            <ListPlus className="w-3.5 h-3.5" /> Bulk Add
          </button>
          <button
            onClick={() => fileRef.current?.click()}
            className="studio-btn-secondary flex items-center gap-1.5 text-xs"
          >
            <Upload className="w-3.5 h-3.5" /> Import CSV
          </button>
          <input
            ref={fileRef}
            type="file"
            accept=".csv,text/csv"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0]
              if (f) csvMutation.mutate({ cid: selectedChannelId, file: f })
              e.target.value = ''
            }}
          />
        </div>
      </div>

      {feedback && (
        <div
          className={`px-4 py-2.5 rounded-lg text-xs border ${
            feedback.type === 'ok'
              ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
              : 'bg-red-500/10 text-red-300 border-red-500/30'
          }`}
        >
          {feedback.text}
        </div>
      )}

      {/* Single Add Form */}
      <div className="studio-card p-5 space-y-3">
        <div className="text-xs font-mono uppercase tracking-wider text-zinc-400">Add New Topic</div>
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
          <div className="md:col-span-3">
            <select
              className="studio-input w-full"
              value={selectedChannelId}
              onChange={(e) => setChannelId(Number(e.target.value))}
            >
              {channels.map((ch) => (
                <option key={ch.id} value={ch.id}>{ch.name}</option>
              ))}
            </select>
          </div>
          <div className="md:col-span-6">
            <input
              className="studio-input w-full"
              placeholder="Topic title (e.g. How Amul Became India's Dairy Giant)"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>
          <div className="md:col-span-3">
            <button
              className="studio-btn-primary w-full flex items-center justify-center gap-1.5"
              disabled={addMutation.isPending || title.trim().length < 3}
              onClick={() =>
                addMutation.mutate({
                  channel_id: selectedChannelId,
                  title: title.trim(),
                  description,
                  research_notes: notes,
                })
              }
            >
              <Plus className="w-4 h-4" /> Add Topic
            </button>
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <input
            className="studio-input w-full text-xs"
            placeholder="Optional description / angle"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <input
            className="studio-input w-full text-xs"
            placeholder="Optional research notes or source reminders"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
          />
        </div>
      </div>

      {/* Bulk Add Drawer */}
      {showBulk && (
        <div className="studio-card p-5 space-y-3 border-amber-500/30">
          <div className="text-xs font-mono uppercase tracking-wider text-amber-300">
            Bulk Add Topics (one per line) → {channels.find((c) => c.id === selectedChannelId)?.name}
          </div>
          <textarea
            rows={4}
            className="studio-input w-full font-mono text-xs"
            placeholder={'How Amul Became India\'s Dairy Giant\nWhy Nokia Lost the Smartphone Market\nHow McDonald\'s Became a Global Empire'}
            value={bulkText}
            onChange={(e) => setBulkText(e.target.value)}
          />
          <div className="flex justify-end gap-2">
            <button onClick={() => setShowBulk(false)} className="studio-btn-secondary text-xs">Cancel</button>
            <button
              className="studio-btn-primary text-xs"
              disabled={!bulkText.trim() || bulkMutation.isPending}
              onClick={() =>
                bulkMutation.mutate({
                  channel_id: selectedChannelId,
                  titles: bulkText.split('\n').map((l) => l.trim()).filter(Boolean),
                })
              }
            >
              Add All Lines
            </button>
          </div>
        </div>
      )}

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-zinc-500 absolute left-3 top-2.5" />
          <input
            className="studio-input w-full pl-9"
            placeholder="Search topics…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select
          className="studio-input"
          value={filterChannel ?? ''}
          onChange={(e) => setFilterChannel(e.target.value ? Number(e.target.value) : undefined)}
        >
          <option value="">All Channels</option>
          {channels.map((ch) => (
            <option key={ch.id} value={ch.id}>{ch.name}</option>
          ))}
        </select>
        <select className="studio-input" value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)}>
          <option value="all">All Statuses</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
      </div>

      {/* Topic Table */}
      <div className="studio-card overflow-hidden">
        {isLoading ? (
          <div className="p-6 text-sm text-zinc-400">Loading topics…</div>
        ) : topics.length === 0 ? (
          <div className="p-10 text-center text-sm text-zinc-500">
            No topics match your current filter. Add your first topic above.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-[#0e1015] border-b border-[#252934] text-[11px] font-mono uppercase tracking-wider text-zinc-500">
                <tr>
                  <th className="px-4 py-3">Topic</th>
                  <th className="px-4 py-3">Channel</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#252934]">
                {topics.map((t) => (
                  <tr key={t.id} className="hover:bg-[#161922] transition-colors">
                    <td className="px-4 py-3">
                      <div className="font-medium text-zinc-100">{t.title}</div>
                      {(t.description || t.research_notes) && (
                        <div className="text-xs text-zinc-500 mt-0.5 line-clamp-1">
                          {t.description || t.research_notes}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center gap-2 text-xs text-zinc-300">
                        <span
                          className="w-2 h-2 rounded-full"
                          style={{ backgroundColor: t.channel_accent || '#f59e0b' }}
                        />
                        {t.channel_name}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <select
                        className={`text-xs px-2 py-1 rounded border bg-transparent outline-none ${statusBadge[t.status] || statusBadge.pending}`}
                        value={t.status}
                        onChange={(e) =>
                          statusMutation.mutate({ id: t.id, status: e.target.value as Topic['status'] })
                        }
                      >
                        {STATUSES.map((s) => (
                          <option key={s} value={s} className="bg-[#12141a] text-zinc-100">
                            {s}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => deleteMutation.mutate(t.id)}
                        className="text-zinc-500 hover:text-red-400 p-1 transition-colors"
                        title="Delete topic"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
