import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { FileText, Sparkles, CheckCircle2, Film, Plus, Wand2, ArrowRight, Copy } from 'lucide-react'
import { api } from '../services/api'

export function ScriptsPage() {
  const qc = useQueryClient()
  const navigate = useNavigate()
  const [selectedScriptId, setSelectedScriptId] = useState<number | null>(null)
  const [showNew, setShowNew] = useState(false)
  const [pasteText, setPasteText] = useState('')
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const [topicId, setTopicId] = useState<number>(1)
  const [form, setForm] = useState({
    hook: '',
    introduction: '',
    main_explanation: '',
    supporting_facts: '',
    conclusion: '',
    cta: '',
  })

  const { data: topics = [] } = useQuery({ queryKey: ['topics'], queryFn: () => api.getTopics() })
  const { data: scripts = [] } = useQuery({ queryKey: ['scripts'], queryFn: api.getScripts })
  const { data: assets = [] } = useQuery({ queryKey: ['assets'], queryFn: api.getAssets })

  const activeId = selectedScriptId ?? scripts[0]?.id ?? null
  const { data: activeScript } = useQuery({
    queryKey: ['script', activeId],
    queryFn: () => api.getScript(activeId!),
    enabled: Boolean(activeId),
  })

  const refreshAll = () => {
    qc.invalidateQueries({ queryKey: ['scripts'] })
    qc.invalidateQueries({ queryKey: ['script', activeId] })
    qc.invalidateQueries({ queryKey: ['assets'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const createMutation = useMutation({
    mutationFn: api.createScript,
    onSuccess: (s) => {
      setShowNew(false)
      setSelectedScriptId(s.id)
      setFeedback({ type: 'ok', text: `Created Script v${s.version} (${s.word_count} words, ~${s.estimated_duration_sec}s).` })
      refreshAll()
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const planMutation = useMutation({
    mutationFn: api.planScenes,
    onSuccess: (s) => {
      setFeedback({ type: 'ok', text: `Planned ${s.scenes?.length || 0} scenes validated with Pydantic.` })
      refreshAll()
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const approveMutation = useMutation({
    mutationFn: api.approveScript,
    onSuccess: () => {
      setFeedback({ type: 'ok', text: 'Script approved.' })
      refreshAll()
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const genCardMutation = useMutation({
    mutationFn: api.generateSceneCard,
    onSuccess: (a) => {
      setFeedback({ type: 'ok', text: `Generated editorial visual: ${a.title}` })
      refreshAll()
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const assignAssetMutation = useMutation({
    mutationFn: ({ sceneId, assetId }: { sceneId: number; assetId: number | null }) =>
      api.updateScene(sceneId, { selected_asset_id: assetId }),
    onSuccess: refreshAll,
  })

  const sendToVideoMutation = useMutation({
    mutationFn: (scriptId: number) => api.createVideo({ script_id: scriptId }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['videos'] })
      navigate('/approvals')
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const handleParsePaste = async () => {
    try {
      const res = await api.parsePasteScript(pasteText)
      setForm({
        hook: res.sections.hook || '',
        introduction: res.sections.introduction || '',
        main_explanation: res.sections.main_explanation || '',
        supporting_facts: res.sections.supporting_facts || '',
        conclusion: res.sections.conclusion || '',
        cta: res.sections.cta || '',
      })
      setFeedback({ type: 'ok', text: `Parsed ~${res.word_count} words (~${res.estimated_duration_sec}s).` })
    } catch (e) {
      setFeedback({ type: 'err', text: (e as Error).message })
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-zinc-100">Script Studio & Scene Planner</h1>
          <p className="text-sm text-zinc-400 mt-0.5">
            Structured documentary scripts, paste-from-ChatGPT parser, and Pydantic-validated scene planning.
          </p>
        </div>
        <button onClick={() => setShowNew(!showNew)} className="studio-btn-primary flex items-center gap-1.5 text-xs">
          <Plus className="w-4 h-4" /> New Script
        </button>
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

      {showNew && (
        <div className="studio-card p-5 space-y-4 border-amber-500/30">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="text-xs text-zinc-400 block mb-1">Topic</label>
              <select
                className="studio-input w-full"
                value={topics.some((t) => t.id === topicId) ? topicId : topics[0]?.id || 1}
                onChange={(e) => setTopicId(Number(e.target.value))}
              >
                {topics.map((t) => (
                  <option key={t.id} value={t.id}>{t.title}</option>
                ))}
              </select>
            </div>
            <div className="flex items-end gap-2">
              <textarea
                rows={1}
                className="studio-input flex-1 text-xs"
                placeholder="Paste raw script (Hook / Intro / Story / Facts / Conclusion)…"
                value={pasteText}
                onChange={(e) => setPasteText(e.target.value)}
              />
              <button onClick={handleParsePaste} className="studio-btn-secondary text-xs whitespace-nowrap">
                Parse Paste
              </button>
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {(['hook', 'introduction', 'main_explanation', 'supporting_facts', 'conclusion', 'cta'] as const).map(
              (key) => (
                <div key={key}>
                  <label className="text-[11px] font-mono uppercase text-zinc-500 block mb-1">
                    {key.replace(/_/g, ' ')}
                  </label>
                  <textarea
                    rows={2}
                    className="studio-input w-full text-xs"
                    value={form[key]}
                    onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                  />
                </div>
              )
            )}
          </div>
          <div className="flex justify-end gap-2">
            <button onClick={() => setShowNew(false)} className="studio-btn-secondary text-xs">Cancel</button>
            <button
              className="studio-btn-primary text-xs"
              disabled={createMutation.isPending}
              onClick={() =>
                createMutation.mutate({
                  topic_id: topics.some((t) => t.id === topicId) ? topicId : topics[0]?.id || 1,
                  ...form,
                  source_mode: pasteText.trim() ? 'pasted_llm' : 'manual',
                })
              }
            >
              Save Script Draft
            </button>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Script List */}
        <div className="lg:col-span-4 space-y-2.5">
          {scripts.length === 0 ? (
            <div className="studio-card p-8 text-center text-xs text-zinc-500">
              No scripts yet. Click “New Script” above to draft or paste one.
            </div>
          ) : (
            scripts.map((s) => (
              <button
                key={s.id}
                onClick={() => setSelectedScriptId(s.id)}
                className={`w-full text-left studio-card p-4 transition-colors ${
                  activeId === s.id ? 'border-amber-500/60 bg-[#171a22]' : 'hover:bg-[#151821]'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-medium text-zinc-100 truncate">{s.topic_title}</span>
                  <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-300">
                    v{s.version}
                  </span>
                </div>
                <div className="text-xs text-zinc-500 mt-1">
                  {s.word_count} words • ~{s.estimated_duration_sec}s • {s.scenes_count} scenes
                </div>
                <div className="text-[11px] font-mono mt-1.5 text-amber-400 uppercase">{s.status}</div>
              </button>
            ))
          )}
        </div>

        {/* Active Script & Scene Timeline */}
        <div className="lg:col-span-8 space-y-4">
          {!activeScript ? (
            <div className="studio-card p-12 text-center">
              <FileText className="w-8 h-8 text-zinc-600 mx-auto mb-2" />
              <div className="text-sm text-zinc-400">Select or create a script to plan scenes.</div>
            </div>
          ) : (
            <>
              <div className="studio-card p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="text-base font-semibold text-zinc-100">{activeScript.topic_title}</div>
                    <div className="text-xs text-zinc-400 mt-0.5">
                      {activeScript.channel_name} • {activeScript.word_count} words • Est.{' '}
                      {activeScript.estimated_duration_sec}s
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {activeScript.status !== 'approved' && (
                      <button
                        onClick={() => approveMutation.mutate(activeScript.id)}
                        className="studio-btn-secondary text-xs flex items-center gap-1"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" /> Approve
                      </button>
                    )}
                    <button
                      onClick={() => planMutation.mutate(activeScript.id)}
                      className="studio-btn-secondary text-xs flex items-center gap-1"
                    >
                      <Sparkles className="w-3.5 h-3.5 text-amber-400" /> Plan Scenes
                    </button>
                    <button
                      onClick={() => sendToVideoMutation.mutate(activeScript.id)}
                      className="studio-btn-primary text-xs flex items-center gap-1"
                    >
                      Video Studio <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-[#0e1015] border border-[#252934] text-xs text-zinc-300 whitespace-pre-line leading-relaxed max-h-48 overflow-y-auto">
                  {activeScript.full_text}
                </div>
              </div>

              {/* Scenes Timeline */}
              <div className="space-y-2.5">
                <div className="text-xs font-mono uppercase tracking-wider text-zinc-400">
                  Planned Scenes ({activeScript.scenes?.length || 0})
                </div>
                {(activeScript.scenes || []).map((sc) => (
                  <div key={sc.id} className="studio-card p-4 flex flex-col sm:flex-row sm:items-start justify-between gap-4">
                    <div className="min-w-0 flex-1 space-y-1.5">
                      <div className="flex items-center gap-2">
                        <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
                          SCENE {sc.scene_number}
                        </span>
                        <span className="text-[11px] font-mono text-zinc-500">
                          ~{sc.estimated_duration_sec}s • {sc.transition_type.replace(/_/g, ' ')}
                        </span>
                      </div>
                      <div className="text-sm text-zinc-100">{sc.narration_text}</div>
                      <div className="text-xs text-zinc-500">
                        Keywords: {(sc.search_keywords || []).join(', ')}
                      </div>
                    </div>

                    <div className="w-full sm:w-64 shrink-0 space-y-2">
                      <select
                        className="studio-input w-full text-xs"
                        value={sc.selected_asset_id || ''}
                        onChange={(e) =>
                          assignAssetMutation.mutate({
                            sceneId: sc.id,
                            assetId: e.target.value ? Number(e.target.value) : null,
                          })
                        }
                      >
                        <option value="">— No asset assigned —</option>
                        {assets.map((a) => (
                          <option key={a.id} value={a.id}>
                            [{a.media_type}] {a.title}
                          </option>
                        ))}
                      </select>
                      <button
                        onClick={() => genCardMutation.mutate(sc.id)}
                        disabled={genCardMutation.isPending}
                        className="studio-btn-secondary w-full text-xs flex items-center justify-center gap-1.5"
                      >
                        <Wand2 className="w-3.5 h-3.5 text-amber-400" />
                        Generate Editorial Card
                      </button>
                      {sc.video_prompt && (
                        <button
                          onClick={() => {
                            navigator.clipboard?.writeText(sc.video_prompt || '')
                            setFeedback({ type: 'ok', text: `Copied Scene ${sc.scene_number} prompt for Google Flow / Kling.` })
                          }}
                          className="studio-btn-secondary w-full text-xs flex items-center justify-center gap-1.5"
                        >
                          <Copy className="w-3.5 h-3.5 text-sky-400" />
                          Copy Prompt (Flow / Kling)
                        </button>
                      )}
                      {sc.selected_asset && (
                        <div className="text-[10px] font-mono text-emerald-400 flex items-center gap-1 truncate">
                          <Film className="w-3 h-3 shrink-0" />
                          {sc.selected_asset.license_name}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
