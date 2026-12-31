import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Layers, Play, Pause, RotateCcw } from 'lucide-react'
import { api } from '../services/api'

const STAGES = ['research', 'script', 'scene_plan', 'footage', 'voice', 'captions', 'render', 'seo']

interface BatchJob {
  id: number
  topic_title?: string
  status: string
  current_stage: string
  stage_states: Record<string, string>
  progress: number
  retry_count: number
  error_message?: string | null
}

interface BatchRecord {
  id: number
  name: string
  channel_name?: string
  status: string
  max_concurrency: number
  target_duration_sec: number
  jobs: BatchJob[]
}

export function BatchesPage() {
  const qc = useQueryClient()
  const { data: channels = [] } = useQuery({ queryKey: ['channels'], queryFn: api.getChannels })
  const { data: topics = [] } = useQuery({ queryKey: ['topics'], queryFn: () => api.getTopics() })
  const { data: batches = [] } = useQuery({
    queryKey: ['batches'],
    queryFn: api.getBatches,
    refetchInterval: 4000,
  })

  const [name, setName] = useState('')
  const [channelId, setChannelId] = useState<number>(1)
  const [selectedTopicIds, setSelectedTopicIds] = useState<number[]>([])
  const [duration, setDuration] = useState(45)
  const [concurrency, setConcurrency] = useState(1)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const activeChannelId = channels.some((c) => c.id === channelId) ? channelId : channels[0]?.id || 1
  const channelTopics = topics.filter((t) => t.channel_id === activeChannelId)

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['batches'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
    qc.invalidateQueries({ queryKey: ['videos'] })
  }

  const createMutation = useMutation({
    mutationFn: api.createBatch,
    onSuccess: () => {
      setName('')
      setSelectedTopicIds([])
      setFeedback({ type: 'ok', text: 'Batch created and started in the background.' })
      refresh()
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const pauseMutation = useMutation({ mutationFn: api.pauseBatch, onSuccess: refresh })
  const resumeMutation = useMutation({ mutationFn: api.resumeBatch, onSuccess: refresh })
  const retryMutation = useMutation({ mutationFn: api.retryJob, onSuccess: refresh })

  const toggleTopic = (id: number) => {
    setSelectedTopicIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]))
  }

  const activeChannel = channels.find((c) => c.id === activeChannelId)
  const typedBatches = batches as unknown as BatchRecord[]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-zinc-100">Batch Production</h1>
        <p className="text-sm text-zinc-400 mt-0.5">
          Queue multiple topics for a channel. Each job runs through its own stages and can be retried independently.
        </p>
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

      {/* Create Batch */}
      <div className="studio-card p-5 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <input
            className="studio-input text-xs md:col-span-2"
            placeholder="Batch name (e.g. Batch #001)"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <select
            className="studio-input text-xs"
            value={activeChannelId}
            onChange={(e) => {
              setChannelId(Number(e.target.value))
              setSelectedTopicIds([])
            }}
          >
            {channels.map((ch) => (
              <option key={ch.id} value={ch.id}>{ch.name}</option>
            ))}
          </select>
          <div className="flex gap-2">
            <input
              type="number"
              min={25}
              max={60}
              className="studio-input text-xs w-1/2"
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
              title="Target duration (seconds)"
            />
            <input
              type="number"
              min={1}
              max={4}
              className="studio-input text-xs w-1/2"
              value={concurrency}
              onChange={(e) => setConcurrency(Number(e.target.value))}
              title="Max concurrent jobs"
            />
          </div>
        </div>

        <div className="space-y-2">
          <div className="text-[11px] font-mono uppercase text-zinc-500">
            Select Topics ({selectedTopicIds.length} selected)
          </div>
          {channelTopics.length === 0 ? (
            <div className="text-xs text-zinc-500">No topics for this channel yet.</div>
          ) : (
            <div className="flex flex-wrap gap-2">
              {channelTopics.map((t) => {
                const active = selectedTopicIds.includes(t.id)
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => toggleTopic(t.id)}
                    className={`text-xs px-3 py-1.5 rounded-lg border transition-colors ${
                      active
                        ? 'bg-amber-500/20 text-amber-300 border-amber-500/50'
                        : 'bg-[#0e1015] text-zinc-300 border-[#252934] hover:border-zinc-500'
                    }`}
                  >
                    {t.title}
                  </button>
                )
              })}
            </div>
          )}
        </div>

        <div className="flex justify-end">
          <button
            className="studio-btn-primary text-xs flex items-center gap-1.5"
            disabled={!name.trim() || selectedTopicIds.length === 0 || createMutation.isPending}
            onClick={() =>
              createMutation.mutate({
                name: name.trim(),
                channel_id: activeChannelId,
                topic_ids: selectedTopicIds,
                target_duration_sec: duration,
                editing_style: activeChannel?.editing_style || 'cinematic_documentary',
                caption_style: activeChannel?.caption_style || 'clean_documentary',
                max_concurrency: concurrency,
                auto_start: true,
              })
            }
          >
            <Play className="w-3.5 h-3.5" /> GENERATE BATCH
          </button>
        </div>
      </div>

      {/* Batch List */}
      <div className="space-y-4">
        {typedBatches.length === 0 ? (
          <div className="studio-card p-10 text-center text-sm text-zinc-500">
            <Layers className="w-7 h-7 text-zinc-600 mx-auto mb-2" />
            No batches queued yet.
          </div>
        ) : (
          typedBatches.map((b) => (
            <div key={b.id} className="studio-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="text-sm font-semibold text-zinc-100">{b.name}</div>
                  <div className="text-xs text-zinc-500">
                    {b.channel_name} • Concurrency: {b.max_concurrency} • Status:{' '}
                    <span className="font-mono uppercase text-amber-400">{b.status}</span>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {b.status === 'running' ? (
                    <button
                      onClick={() => pauseMutation.mutate(b.id)}
                      className="studio-btn-secondary text-xs flex items-center gap-1"
                    >
                      <Pause className="w-3.5 h-3.5" /> Pause
                    </button>
                  ) : (
                    <button
                      onClick={() => resumeMutation.mutate(b.id)}
                      className="studio-btn-secondary text-xs flex items-center gap-1"
                    >
                      <Play className="w-3.5 h-3.5" /> Resume
                    </button>
                  )}
                </div>
              </div>

              <div className="space-y-2.5">
                {(b.jobs || []).map((j) => (
                  <div key={j.id} className="p-3 rounded-lg bg-[#0e1015] border border-[#252934] space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-medium text-zinc-100">{j.topic_title}</span>
                      <div className="flex items-center gap-2">
                        <span className="text-[10px] font-mono uppercase text-zinc-400">
                          {j.status} • {Math.round(j.progress)}%
                        </span>
                        {j.status === 'failed' && (
                          <button
                            onClick={() => retryMutation.mutate(j.id)}
                            className="text-[11px] text-amber-400 hover:text-amber-300 flex items-center gap-1"
                          >
                            <RotateCcw className="w-3 h-3" /> Retry
                          </button>
                        )}
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {STAGES.map((st) => {
                        const state = j.stage_states?.[st] || 'pending'
                        const cls =
                          state === 'done'
                            ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                            : state === 'failed'
                              ? 'bg-red-500/15 text-red-300 border-red-500/30'
                              : 'bg-zinc-900 text-zinc-500 border-zinc-800'
                        return (
                          <span key={st} className={`text-[10px] font-mono px-1.5 py-0.5 rounded border ${cls}`}>
                            {st}
                          </span>
                        )
                      })}
                    </div>
                    {j.error_message && <div className="text-[11px] text-red-300">{j.error_message}</div>}
                  </div>
                ))}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
