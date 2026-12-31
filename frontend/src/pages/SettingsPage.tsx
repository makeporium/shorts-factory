import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, AlertTriangle, XCircle, KeyRound, Save, HardDrive } from 'lucide-react'
import { api } from '../services/api'

const SECRET_FIELDS = [
  { key: 'pexels_api_key', label: 'Pexels API Key', hint: 'Optional free stock video API (recommended in Phase 3).' },
  { key: 'pixabay_api_key', label: 'Pixabay API Key', hint: 'Optional free stock video/image API.' },
  { key: 'openai_api_key', label: 'OpenAI API Key', hint: 'Optional. Never required for manual or paste-from-ChatGPT workflows.' },
  { key: 'gemini_api_key', label: 'Gemini API Key', hint: 'Optional LLM provider.' },
]

export function SettingsPage() {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({ queryKey: ['settings'], queryFn: api.getSettings })

  const [concurrency, setConcurrency] = useState(1)
  const [defaultDuration, setDefaultDuration] = useState(45)
  const [monthlyTarget, setMonthlyTarget] = useState(60)
  const [secretInputs, setSecretInputs] = useState<Record<string, string>>({})
  const [savedMsg, setSavedMsg] = useState<string | null>(null)

  useEffect(() => {
    if (data?.settings) {
      setConcurrency(Number(data.settings.max_render_concurrency ?? 1))
      setDefaultDuration(Number(data.settings.default_target_duration_sec ?? 45))
      setMonthlyTarget(Number(data.settings.monthly_production_target ?? 60))
    }
  }, [data])

  const saveMutation = useMutation({
    mutationFn: api.updateSettings,
    onSuccess: () => {
      setSecretInputs({})
      setSavedMsg('Settings saved locally.')
      qc.invalidateQueries({ queryKey: ['settings'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
      setTimeout(() => setSavedMsg(null), 3000)
    },
  })

  if (isLoading || !data) {
    return <div className="text-sm text-zinc-400">Loading settings…</div>
  }

  const env = data.environment

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-zinc-100">Settings & Diagnostics</h1>
        <p className="text-sm text-zinc-400 mt-0.5">
          Local environment status, rendering defaults, and optional API keys stored securely in{' '}
          <code className="font-mono text-xs text-zinc-300">storage/.secrets.json</code> (gitignored).
        </p>
      </div>

      {savedMsg && (
        <div className="px-4 py-2.5 rounded-lg text-xs bg-emerald-500/10 text-emerald-300 border border-emerald-500/30">
          {savedMsg}
        </div>
      )}

      {/* Environment Diagnostics */}
      <div className="studio-card p-5 space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-zinc-100">
          <HardDrive className="w-4 h-4 text-amber-400" />
          Local Tooling Status
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          <div className="p-3 rounded-lg bg-[#0e1015] border border-[#252934] flex items-start gap-2.5">
            {env.ffmpeg.available ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
            ) : (
              <XCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
            )}
            <div className="min-w-0">
              <div className="font-medium text-zinc-200">FFmpeg ({env.ffmpeg.source || 'not found'})</div>
              <div className="text-zinc-500 break-all mt-0.5">{env.ffmpeg.version || 'Install FFmpeg or imageio-ffmpeg.'}</div>
            </div>
          </div>

          <div className="p-3 rounded-lg bg-[#0e1015] border border-[#252934] flex items-start gap-2.5">
            {env.ffprobe.available ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
            ) : (
              <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
            )}
            <div>
              <div className="font-medium text-zinc-200">FFprobe</div>
              <div className="text-zinc-500 mt-0.5">{env.ffprobe.note || env.ffprobe.path}</div>
            </div>
          </div>

          <div className="p-3 rounded-lg bg-[#0e1015] border border-[#252934] flex items-start gap-2.5">
            {env.piper_tts.available ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
            ) : (
              <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
            )}
            <div>
              <div className="font-medium text-zinc-200">Piper TTS (Offline)</div>
              <div className="text-zinc-500 mt-0.5">{env.piper_tts.note || env.piper_tts.path}</div>
            </div>
          </div>

          <div className="p-3 rounded-lg bg-[#0e1015] border border-[#252934] flex items-start gap-2.5">
            {env.edge_tts.available ? (
              <CheckCircle2 className="w-4 h-4 text-sky-400 shrink-0 mt-0.5" />
            ) : (
              <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
            )}
            <div>
              <div className="font-medium text-zinc-200">edge-tts (Free Fallback)</div>
              <div className="text-zinc-500 mt-0.5">{env.edge_tts.note}</div>
            </div>
          </div>
        </div>
        <div className="text-[11px] font-mono text-zinc-500 pt-2">
          DB: {data.paths.database}
        </div>
      </div>

      {/* Production Defaults */}
      <div className="studio-card p-5 space-y-4">
        <div className="text-sm font-semibold text-zinc-100">Production Defaults</div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Max Render Concurrency</label>
            <input
              type="number"
              min={1}
              max={4}
              className="studio-input w-full"
              value={concurrency}
              onChange={(e) => setConcurrency(Number(e.target.value))}
            />
            <div className="text-[11px] text-zinc-500 mt-1">Default: 1 (recommended for desktop CPUs).</div>
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Default Target Duration (sec)</label>
            <input
              type="number"
              min={25}
              max={60}
              className="studio-input w-full"
              value={defaultDuration}
              onChange={(e) => setDefaultDuration(Number(e.target.value))}
            />
          </div>
          <div>
            <label className="text-xs text-zinc-400 block mb-1">Monthly Production Target</label>
            <input
              type="number"
              min={1}
              max={500}
              className="studio-input w-full"
              value={monthlyTarget}
              onChange={(e) => setMonthlyTarget(Number(e.target.value))}
            />
          </div>
        </div>
      </div>

      {/* Optional API Keys */}
      <div className="studio-card p-5 space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-zinc-100">
          <KeyRound className="w-4 h-4 text-amber-400" />
          Optional API Keys (Never Required)
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {SECRET_FIELDS.map((field) => {
            const configured = data.secrets_configured[field.key]
            return (
              <div key={field.key}>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-xs text-zinc-300">{field.label}</label>
                  <span
                    className={`text-[10px] font-mono px-1.5 py-0.5 rounded border ${
                      configured
                        ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
                        : 'bg-zinc-800 text-zinc-500 border-zinc-700'
                    }`}
                  >
                    {configured ? 'CONFIGURED' : 'NOT SET'}
                  </span>
                </div>
                <input
                  type="password"
                  className="studio-input w-full font-mono text-xs"
                  placeholder={configured ? '•••••••• (enter new value to replace)' : 'Paste optional key…'}
                  value={secretInputs[field.key] || ''}
                  onChange={(e) => setSecretInputs({ ...secretInputs, [field.key]: e.target.value })}
                />
                <div className="text-[11px] text-zinc-500 mt-1">{field.hint}</div>
              </div>
            )
          })}
        </div>
        <div className="flex justify-end">
          <button
            className="studio-btn-primary flex items-center gap-1.5"
            disabled={saveMutation.isPending}
            onClick={() =>
              saveMutation.mutate({
                settings: {
                  max_render_concurrency: concurrency,
                  default_target_duration_sec: defaultDuration,
                  monthly_production_target: monthlyTarget,
                },
                secrets: Object.fromEntries(
                  Object.entries(secretInputs).filter(([, v]) => v.trim() !== '')
                ),
              })
            }
          >
            <Save className="w-4 h-4" /> Save Settings
          </button>
        </div>
      </div>
    </div>
  )
}
