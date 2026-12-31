import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Upload, Trash2, ShieldCheck, Search, Download } from 'lucide-react'
import { api } from '../services/api'

interface SearchHit {
  external_id: string
  title: string
  media_type: string
  source_platform: string
  source_url: string
  download_url: string
  preview_url?: string
  creator: string
  license_name: string
  license_url: string
  attribution_required: boolean
  width?: number
  height?: number
  duration_sec?: number
  orientation: string
  relevance_score: number
  warning?: string | null
}

export function AssetsPage() {
  const qc = useQueryClient()
  const { data: assets = [], isLoading } = useQuery({ queryKey: ['assets'], queryFn: api.getAssets })

  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState<SearchHit[]>([])
  const [searchNotes, setSearchNotes] = useState<string[]>([])

  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [mediaType, setMediaType] = useState('video')
  const [sourcePlatform, setSourcePlatform] = useState('pexels')
  const [sourceUrl, setSourceUrl] = useState('')
  const [creator, setCreator] = useState('')
  const [licenseName, setLicenseName] = useState('')
  const [attribution, setAttribution] = useState(false)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const searchMutation = useMutation({
    mutationFn: () => api.searchFootage({ query: searchQuery, limit: 8 }),
    onSuccess: (res) => {
      setSearchResults(res.results as unknown as SearchHit[])
      setSearchNotes(res.notes || [])
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const downloadMutation = useMutation({
    mutationFn: (hit: SearchHit) => api.downloadFootage(hit as unknown as Record<string, unknown>),
    onSuccess: () => {
      setFeedback({ type: 'ok', text: 'Downloaded stock asset and saved licence record.' })
      qc.invalidateQueries({ queryKey: ['assets'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const uploadMutation = useMutation({
    mutationFn: api.uploadAsset,
    onSuccess: (a) => {
      setFile(null)
      setTitle('')
      setSourceUrl('')
      setCreator('')
      setLicenseName('')
      setFeedback({ type: 'ok', text: `Registered "${a.title}".` })
      qc.invalidateQueries({ queryKey: ['assets'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
    onError: (e: Error) => setFeedback({ type: 'err', text: e.message }),
  })

  const deleteMutation = useMutation({
    mutationFn: api.deleteAsset,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['assets'] }),
  })

  const handleUpload = () => {
    if (!file) return
    const form = new FormData()
    form.append('file', file)
    form.append('title', title)
    form.append('media_type', mediaType)
    form.append('source_platform', sourcePlatform)
    form.append('source_url', sourceUrl)
    form.append('creator', creator)
    form.append('license_name', licenseName)
    form.append('attribution_required', String(attribution))
    uploadMutation.mutate(form)
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-zinc-100">Asset Library</h1>
        <p className="text-sm text-zinc-400 mt-0.5">
          Search NASA Videos (no key needed), Wikimedia Commons, Pexels, and Pixabay, or upload clips manually.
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

      {/* Stock Footage Search */}
      <div className="studio-card p-5 space-y-3">
        <div className="text-xs font-mono uppercase tracking-wider text-zinc-400 flex items-center gap-2">
          <Search className="w-3.5 h-3.5 text-amber-400" /> Search Stock Libraries
        </div>
        <div className="flex gap-2">
          <input
            className="studio-input flex-1 text-xs"
            placeholder="e.g. Indian dairy farm, Anand Gujarat, Mumbai railway"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && searchQuery.trim() && searchMutation.mutate()}
          />
          <button
            className="studio-btn-primary text-xs"
            disabled={!searchQuery.trim() || searchMutation.isPending}
            onClick={() => searchMutation.mutate()}
          >
            {searchMutation.isPending ? 'Searching…' : 'Search'}
          </button>
        </div>
        {searchNotes.length > 0 && (
          <div className="text-[11px] text-zinc-500">{searchNotes.join(' • ')}</div>
        )}
        {searchResults.length > 0 && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-2">
            {searchResults.map((hit) => (
              <div key={hit.external_id} className="rounded-lg bg-[#0e1015] border border-[#252934] overflow-hidden flex flex-col">
                {hit.preview_url && (
                  <img src={hit.preview_url} alt={hit.title} className="h-28 w-full object-cover" />
                )}
                <div className="p-2.5 flex-1 flex flex-col justify-between gap-2 text-[11px]">
                  <div>
                    <div className="text-zinc-200 font-medium line-clamp-2">{hit.title}</div>
                    <div className="text-zinc-500 mt-0.5">
                      {hit.source_platform} • {hit.license_name}
                    </div>
                    <div className="text-amber-400 font-mono mt-0.5">Score: {hit.relevance_score}/100</div>
                    {hit.warning && <div className="text-amber-300/80 mt-0.5">{hit.warning}</div>}
                  </div>
                  <button
                    onClick={() => downloadMutation.mutate(hit)}
                    disabled={downloadMutation.isPending}
                    className="studio-btn-secondary w-full text-[11px] py-1.5 flex items-center justify-center gap-1"
                  >
                    <Download className="w-3 h-3" /> Save to Library
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Manual Licensed Import */}
      <div className="studio-card p-5 space-y-3">
        <div className="text-xs font-mono uppercase tracking-wider text-zinc-400 flex items-center gap-2">
          <Upload className="w-3.5 h-3.5 text-amber-400" /> Manual Upload
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <input type="file" className="studio-input text-xs" onChange={(e) => setFile(e.target.files?.[0] || null)} />
          <input className="studio-input text-xs" placeholder="Asset title" value={title} onChange={(e) => setTitle(e.target.value)} />
          <select className="studio-input text-xs" value={mediaType} onChange={(e) => setMediaType(e.target.value)}>
            <option value="video">Video</option>
            <option value="image">Image</option>
            <option value="audio">Audio</option>
          </select>
          <select className="studio-input text-xs" value={sourcePlatform} onChange={(e) => setSourcePlatform(e.target.value)}>
            <option value="pexels">Pexels</option>
            <option value="pixabay">Pixabay</option>
            <option value="wikimedia">Wikimedia Commons</option>
            <option value="manual">Manual / Owned</option>
          </select>
          <input className="studio-input text-xs" placeholder="Source URL (required)" value={sourceUrl} onChange={(e) => setSourceUrl(e.target.value)} />
          <input className="studio-input text-xs" placeholder="Licence name (required)" value={licenseName} onChange={(e) => setLicenseName(e.target.value)} />
          <input className="studio-input text-xs" placeholder="Creator" value={creator} onChange={(e) => setCreator(e.target.value)} />
          <label className="flex items-center gap-2 text-xs text-zinc-300 px-2">
            <input type="checkbox" checked={attribution} onChange={(e) => setAttribution(e.target.checked)} />
            Attribution required
          </label>
          <button
            className="studio-btn-primary text-xs"
            disabled={!file || !sourceUrl.trim() || !licenseName.trim() || uploadMutation.isPending}
            onClick={handleUpload}
          >
            Register & Upload
          </button>
        </div>
      </div>

      {/* Register Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {isLoading ? (
          <div className="text-sm text-zinc-400">Loading…</div>
        ) : assets.length === 0 ? (
          <div className="studio-card p-10 text-center text-sm text-zinc-500 col-span-full">No assets yet.</div>
        ) : (
          assets.map((a) => (
            <div key={a.id} className="studio-card overflow-hidden flex flex-col">
              {(a.media_type === 'image' || a.media_type === 'graphic') && a.preview_url && (
                <div className="h-44 bg-[#090a0d] flex items-center justify-center overflow-hidden border-b border-[#252934]">
                  <img src={a.preview_url} alt={a.title} className="h-full object-contain" />
                </div>
              )}
              <div className="p-4 flex-1 flex flex-col justify-between gap-3">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-300">
                      {a.media_type} • {a.source_platform}
                    </span>
                    <button onClick={() => deleteMutation.mutate(a.id)} className="text-zinc-500 hover:text-red-400">
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                  <div className="text-sm font-medium text-zinc-100 mt-2 line-clamp-1">{a.title}</div>
                  <div className="text-[11px] text-emerald-400 mt-1 flex items-center gap-1">
                    <ShieldCheck className="w-3.5 h-3.5 shrink-0" />
                    {a.license_name}
                  </div>
                </div>
                <div className="text-[10px] font-mono text-zinc-600 truncate">{a.source_url}</div>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
