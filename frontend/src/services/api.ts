import type {
  ChannelSummary,
  DashboardResponse,
  SettingsResponse,
  Topic,
  ScriptItem,
  SceneItem,
  StockAsset,
  VideoItem,
} from '../types/api'

const BASE = '/api'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: init?.body instanceof FormData
      ? init.headers
      : { 'Content-Type': 'application/json', ...(init?.headers || {}) },
  })
  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const data = await res.json()
      if (data?.detail) message = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)
    } catch {
      // ignore json parse error
    }
    throw new Error(message)
  }
  return res.json() as Promise<T>
}

export const api = {
  getDashboard: () => request<DashboardResponse>('/dashboard'),
  getChannels: () => request<ChannelSummary[]>('/channels'),
  updateChannel: (id: number, body: Partial<ChannelSummary>) =>
    request<ChannelSummary>(`/channels/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  toggleChannel: (id: number) =>
    request<ChannelSummary>(`/channels/${id}/toggle`, { method: 'POST' }),

  getTopics: (params?: { channel_id?: number; status?: string; search?: string }) => {
    const qs = new URLSearchParams()
    if (params?.channel_id) qs.set('channel_id', String(params.channel_id))
    if (params?.status && params.status !== 'all') qs.set('status', params.status)
    if (params?.search) qs.set('search', params.search)
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request<Topic[]>(`/topics${suffix}`)
  },
  createTopic: (body: {
    channel_id: number
    title: string
    description?: string
    research_notes?: string
    status?: string
    priority?: number
  }) => request<Topic>('/topics', { method: 'POST', body: JSON.stringify(body) }),
  createTopicsBulk: (body: { channel_id: number; titles: string[]; description?: string; priority?: number }) =>
    request<{ created_count: number; skipped_duplicates: string[] }>('/topics/bulk', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  importTopicsCsv: (channelId: number, file: File) => {
    const form = new FormData()
    form.append('channel_id', String(channelId))
    form.append('file', file)
    return request<{ created_count: number; skipped_duplicates: string[]; filename: string }>('/topics/import-csv', {
      method: 'POST',
      body: form,
    })
  },
  updateTopic: (id: number, body: Partial<Topic>) =>
    request<Topic>(`/topics/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteTopic: (id: number) => request<{ deleted: boolean }>(`/topics/${id}`, { method: 'DELETE' }),

  // Scripts & Scenes (Phase 2)
  getScripts: () => request<ScriptItem[]>('/scripts'),
  getScript: (id: number) => request<ScriptItem>(`/scripts/${id}`),
  createScript: (body: {
    topic_id: number
    hook: string
    introduction: string
    main_explanation: string
    supporting_facts: string
    conclusion: string
    cta: string
    target_duration_sec?: number
    source_mode?: string
  }) => request<ScriptItem>('/scripts', { method: 'POST', body: JSON.stringify(body) }),
  updateScript: (id: number, body: Partial<ScriptItem>) =>
    request<ScriptItem>(`/scripts/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  approveScript: (id: number) => request<ScriptItem>(`/scripts/${id}/approve`, { method: 'POST' }),
  planScenes: (id: number) => request<ScriptItem>(`/scripts/${id}/plan-scenes`, { method: 'POST' }),
  parsePasteScript: (raw_text: string) =>
    request<{ sections: Record<string, string>; word_count: number; estimated_duration_sec: number }>(
      '/scripts/parse-paste',
      { method: 'POST', body: JSON.stringify({ raw_text }) }
    ),
  updateScene: (sceneId: number, body: Partial<SceneItem>) =>
    request<SceneItem>(`/scripts/scenes/${sceneId}`, { method: 'PATCH', body: JSON.stringify(body) }),

  // Assets & Licence Register (Phase 2)
  getAssets: () => request<StockAsset[]>('/assets'),
  uploadAsset: (form: FormData) => request<StockAsset>('/assets/upload', { method: 'POST', body: form }),
  generateSceneCard: (sceneId: number) =>
    request<StockAsset>(`/assets/generate-card/${sceneId}`, { method: 'POST' }),
  deleteAsset: (id: number) => request<{ deleted: boolean }>(`/assets/${id}`, { method: 'DELETE' }),

  // Videos, Voice, Render, SEO, Approval (Phase 2)
  getVideos: () => request<VideoItem[]>('/videos'),
  getVideo: (id: number) => request<VideoItem>(`/videos/${id}`),
  createVideo: (body: { script_id: number; editing_style?: string; caption_style?: string }) =>
    request<VideoItem>('/videos', { method: 'POST', body: JSON.stringify(body) }),
  generateVoice: (videoId: number, body: { voice_profile_id?: number; speed?: number }) =>
    request<{ video: VideoItem; voice: { duration_sec: number; word_timestamps: number }; captions_count: number }>(
      `/videos/${videoId}/generate-voice`,
      { method: 'POST', body: JSON.stringify(body) }
    ),
  generateSeo: (videoId: number) =>
    request<VideoItem>(`/videos/${videoId}/generate-seo`, { method: 'POST' }),
  renderVideo: (videoId: number) =>
    request<{ video: VideoItem; specs: Record<string, unknown> }>(`/videos/${videoId}/render`, { method: 'POST' }),
  getVideoQc: (videoId: number) =>
    request<{ passed: boolean; errors: string[]; warnings: string[]; specs: Record<string, unknown> }>(
      `/videos/${videoId}/qc`
    ),
  decideApproval: (videoId: number, decision: 'approved' | 'rejected' | 'changes_requested', note = '') =>
    request<VideoItem>(`/videos/${videoId}/approval`, {
      method: 'POST',
      body: JSON.stringify({ decision, note }),
    }),
  exportVideo: (videoId: number) =>
    request<{ exported: boolean; export_dir: string; files: string[] }>(`/videos/${videoId}/export`, {
      method: 'POST',
    }),

  getSettings: () => request<SettingsResponse>('/settings'),
  updateSettings: (body: { settings?: Record<string, unknown>; secrets?: Record<string, string | null> }) =>
    request<{ updated: boolean; secrets_configured: Record<string, boolean> }>('/settings', {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),

  getBatches: () => request<Array<Record<string, unknown>>>('/batches'),
  createBatch: (body: {
    name: string
    channel_id: number
    topic_ids: number[]
    target_duration_sec: number
    editing_style: string
    caption_style: string
    max_concurrency: number
    auto_start: boolean
  }) => request<Record<string, unknown>>('/batches', { method: 'POST', body: JSON.stringify(body) }),
  pauseBatch: (id: number) => request<Record<string, unknown>>(`/batches/${id}/pause`, { method: 'POST' }),
  resumeBatch: (id: number) => request<Record<string, unknown>>(`/batches/${id}/resume`, { method: 'POST' }),
  retryJob: (jobId: number) => request<Record<string, unknown>>(`/batches/jobs/${jobId}/retry`, { method: 'POST' }),
  searchFootage: (body: { query: string; sources?: string[]; limit?: number }) =>
    request<{ query: string; results: Array<Record<string, unknown>>; notes: string[] }>('/footage/search', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  downloadFootage: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>('/footage/download', { method: 'POST', body: JSON.stringify(body) }),
  getAnalytics: () =>
    request<{ youtube_connected: boolean; snapshots_count: number; message: string; snapshots: unknown[] }>(
      '/analytics'
    ),
}
