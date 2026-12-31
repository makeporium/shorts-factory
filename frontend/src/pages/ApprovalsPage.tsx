import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Mic, Play, CheckCircle2, XCircle, Download, Sparkles, ShieldCheck, AlertTriangle } from 'lucide-react'
import { api } from '../services/api'

export function ApprovalsPage() {
  const qc = useQueryClient()
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [voiceId, setVoiceId] = useState<number | undefined>(undefined)
  const [note, setNote] = useState('')
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const { data: videos = [] } = useQuery({ queryKey: ['videos'], queryFn: api.getVideos })
  const { data: settings } = useQuery({ queryKey: ['settings'], queryFn: api.getSettings })

  const activeVideo = videos.find((v) => v.id === selectedId) || videos[0] || null
  const ttsProfiles = (settings?.voice_profiles || []).filter(
    (p) => p.provider === 'edge_tts' || p.provider === 'piper' || p.provider === 'windows_sapi'
  )

  const { data: qcReport } = useQuery({
    queryKey: ['video-qc', activeVideo?.id, activeVideo?.output_url],
    queryFn: () => api.getVideoQc(activeVideo!.id),
    enabled: Boolean(activeVideo?.id && activeVideo?.output_url),
  })

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['videos'] })
    qc.invalidateQueries({ queryKey: ['video-qc'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const voiceMutation = useMutation({
    mutationFn: (vid: number) => api.generateVoice(vid, { voice_profile_id: voiceId }),
    onSuccess: (res) => {
      setFeedback({
        type: 'ok',
        text: `Generated ${res.voice.duration_sec}s narration with ${res.captions_count} caption cues.`,
      })
      refresh()
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const renderMutation = useMutation({
    mutationFn: (vid: number) => api.renderVideo(vid),
    onSuccess: (res) => {
      setFeedback({
        type: 'ok',
        text: `Rendered 1080×1920 MP4 (${res.video.duration_sec}s).`,
      })
      refresh()
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const seoMutation = useMutation({
    mutationFn: api.generateSeo,
    onSuccess: () => {
      setFeedback({ type: 'ok', text: 'Updated SEO metadata.' })
      refresh()
    },
  })

  const approveMutation = useMutation({
    mutationFn: ({ id, decision }: { id: number; decision: 'approved' | 'rejected' }) =>
      api.decideApproval(id, decision, note),
    onSuccess: (v) => {
      setNote('')
      setFeedback({ type: 'ok', text: `Marked as ${v.status}.` })
      refresh()
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const exportMutation = useMutation({
    mutationFn: api.exportVideo,
    onSuccess: (res) => {
      setFeedback({ type: 'ok', text: `Exported bundle to ${res.export_dir}` })
      refresh()
    },
  })

  const qcBlocked = Boolean(qcReport && !qcReport.passed)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-zinc-100">Render & Approval Studio</h1>
        <p className="text-sm text-zinc-400 mt-0.5">
          Preview renders, review quality checks and asset licences, then approve or export.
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

      {videos.length === 0 ? (
        <div className="studio-card p-12 text-center text-sm text-zinc-500">
          No video projects yet. Open Script Studio to plan scenes and create one.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-4 space-y-2.5">
            {videos.map((v) => (
              <button
                key={v.id}
                onClick={() => setSelectedId(v.id)}
                className={`w-full text-left studio-card p-4 transition-colors ${
                  activeVideo?.id === v.id ? 'border-amber-500/60 bg-[#171a22]' : 'hover:bg-[#151821]'
                }`}
              >
                <div className="text-sm font-medium text-zinc-100 truncate">{v.title}</div>
                <div className="text-xs text-zinc-500 mt-1">
                  {v.channel_name} • {v.duration_sec ? `${v.duration_sec.toFixed(1)}s` : 'Unrendered'}
                </div>
                <div className="text-[10px] font-mono uppercase text-amber-400 mt-1.5">{v.status}</div>
              </button>
            ))}
          </div>

          {activeVideo && (
            <div className="lg:col-span-8 space-y-4">
              {/* Preview + Controls */}
              <div className="studio-card p-5 grid grid-cols-1 md:grid-cols-12 gap-5">
                <div className="md:col-span-5">
                  <div className="aspect-[9/16] rounded-lg bg-[#090a0d] border border-[#252934] overflow-hidden flex items-center justify-center">
                    {activeVideo.output_url ? (
                      <video
                        key={activeVideo.output_url}
                        src={activeVideo.output_url}
                        controls
                        className="w-full h-full object-contain"
                      />
                    ) : (
                      <div className="text-center p-4 text-xs text-zinc-500">
                        Not rendered yet. Generate voiceover, then render the MP4.
                      </div>
                    )}
                  </div>
                </div>

                <div className="md:col-span-7 space-y-4">
                  <div>
                    <h2 className="text-base font-semibold text-zinc-100">{activeVideo.title}</h2>
                    <div className="text-xs text-zinc-400 mt-0.5">
                      {activeVideo.width}×{activeVideo.height} • {activeVideo.fps} FPS •{' '}
                      <span className="text-amber-300 font-mono uppercase">{activeVideo.status}</span>
                    </div>
                  </div>

                  {/* Voice Controls */}
                  <div className="p-3 rounded-lg bg-[#0e1015] border border-[#252934] space-y-2.5">
                    <div className="text-[11px] font-mono uppercase text-zinc-400 flex items-center gap-1.5">
                      <Mic className="w-3.5 h-3.5 text-amber-400" /> Narration & Captions
                    </div>
                    <div className="flex gap-2">
                      <select
                        className="studio-input flex-1 text-xs"
                        value={voiceId ?? ttsProfiles[0]?.id ?? ''}
                        onChange={(e) => setVoiceId(Number(e.target.value))}
                      >
                        {ttsProfiles.map((p) => (
                          <option key={p.id} value={p.id}>{p.name}</option>
                        ))}
                      </select>
                      <button
                        onClick={() => voiceMutation.mutate(activeVideo.id)}
                        disabled={voiceMutation.isPending}
                        className="studio-btn-secondary text-xs whitespace-nowrap"
                      >
                        {voiceMutation.isPending ? 'Generating…' : 'Generate Voice'}
                      </button>
                    </div>
                    {activeVideo.voiceover_url && (
                      <audio controls src={activeVideo.voiceover_url} className="w-full h-8" />
                    )}
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() => renderMutation.mutate(activeVideo.id)}
                      disabled={renderMutation.isPending || !activeVideo.voiceover_url}
                      className="studio-btn-primary text-xs flex items-center gap-1.5"
                    >
                      <Play className="w-3.5 h-3.5" />
                      {renderMutation.isPending ? 'Rendering…' : 'Render 1080×1920 MP4'}
                    </button>
                    <button
                      onClick={() => seoMutation.mutate(activeVideo.id)}
                      className="studio-btn-secondary text-xs flex items-center gap-1.5"
                    >
                      <Sparkles className="w-3.5 h-3.5 text-amber-400" /> Refresh SEO
                    </button>
                  </div>

                  {/* Quality Control Report */}
                  {qcReport && (
                    <div className="p-3 rounded-lg bg-[#0e1015] border border-[#252934] space-y-2 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-mono uppercase text-[11px] text-zinc-400">Quality Checks</span>
                        <span
                          className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                            qcReport.passed
                              ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
                              : 'bg-red-500/10 text-red-300 border-red-500/30'
                          }`}
                        >
                          {qcReport.passed ? 'PASSED' : 'BLOCKED'}
                        </span>
                      </div>
                      {qcReport.errors.map((err, i) => (
                        <div key={`e-${i}`} className="flex items-start gap-1.5 text-red-300">
                          <XCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                          <span>{err}</span>
                        </div>
                      ))}
                      {qcReport.warnings.map((w, i) => (
                        <div key={`w-${i}`} className="flex items-start gap-1.5 text-amber-300/90">
                          <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                          <span>{w}</span>
                        </div>
                      ))}
                      {qcReport.errors.length === 0 && qcReport.warnings.length === 0 && (
                        <div className="text-emerald-400">All checks passed with no warnings.</div>
                      )}
                    </div>
                  )}

                  {activeVideo.output_url && (
                    <div className="space-y-2.5 pt-2 border-t border-[#252934]">
                      <input
                        className="studio-input w-full text-xs"
                        placeholder="Optional reviewer note…"
                        value={note}
                        onChange={(e) => setNote(e.target.value)}
                      />
                      <div className="flex flex-wrap gap-2">
                        <button
                          onClick={() => approveMutation.mutate({ id: activeVideo.id, decision: 'approved' })}
                          disabled={qcBlocked}
                          title={qcBlocked ? 'Fix blocking QC errors before approving' : undefined}
                          className="studio-btn-secondary text-xs flex items-center gap-1.5 text-emerald-300 border-emerald-500/30 disabled:opacity-40"
                        >
                          <CheckCircle2 className="w-3.5 h-3.5" /> Approve
                        </button>
                        <button
                          onClick={() => approveMutation.mutate({ id: activeVideo.id, decision: 'rejected' })}
                          className="studio-btn-secondary text-xs flex items-center gap-1.5 text-rose-300 border-rose-500/30"
                        >
                          <XCircle className="w-3.5 h-3.5" /> Reject
                        </button>
                        <button
                          onClick={() => exportMutation.mutate(activeVideo.id)}
                          className="studio-btn-secondary text-xs flex items-center gap-1.5"
                        >
                          <Download className="w-3.5 h-3.5" /> Export Bundle
                        </button>
                      </div>
                    </div>
                  )}

                  {activeVideo.error_message && (
                    <div className="text-xs text-red-300 bg-red-950/30 border border-red-500/30 p-2.5 rounded">
                      {activeVideo.error_message}
                    </div>
                  )}
                </div>
              </div>

              {/* SEO Metadata */}
              {activeVideo.metadata && (
                <div className="studio-card p-5 space-y-2.5 text-xs">
                  <div className="text-xs font-mono uppercase tracking-wider text-zinc-400">SEO Metadata</div>
                  <div>
                    <span className="text-zinc-500">Recommended:</span>{' '}
                    <span className="text-zinc-100 font-medium">{activeVideo.metadata.recommended_title}</span>
                  </div>
                  <div className="text-zinc-400">
                    Alternates: {activeVideo.metadata.title_options.slice(1).join(' • ')}
                  </div>
                  <div className="text-zinc-300 whitespace-pre-line bg-[#0e1015] border border-[#252934] p-3 rounded">
                    {activeVideo.metadata.description}
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {activeVideo.metadata.hashtags.map((h) => (
                      <span key={h} className="px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 font-mono text-[11px]">
                        {h}
                      </span>
                    ))}
                  </div>
                  <div className="text-zinc-500">
                    Cover text: <span className="font-mono text-zinc-300">{activeVideo.metadata.cover_text}</span>
                  </div>
                </div>
              )}

              {/* Asset Licences Used */}
              {activeVideo.asset_licenses.length > 0 && (
                <div className="studio-card p-5 space-y-2 text-xs">
                  <div className="text-xs font-mono uppercase tracking-wider text-zinc-400 flex items-center gap-1.5">
                    <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
                    Asset Licences ({activeVideo.asset_licenses.length} scenes)
                  </div>
                  <div className="divide-y divide-[#252934]">
                    {activeVideo.asset_licenses.map((al) => (
                      <div key={al.scene_number} className="py-2 flex items-center justify-between gap-2">
                        <span className="text-zinc-200 truncate">
                          Scene {al.scene_number}: {al.title}
                        </span>
                        <span className="text-[11px] font-mono text-emerald-400 shrink-0">
                          {al.license_name}
                          {al.attribution_required ? ' (attr. req.)' : ''}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
