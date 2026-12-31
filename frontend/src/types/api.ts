export interface StockAsset {
  id: number
  asset_uid: string
  title: string
  media_type: 'video' | 'image' | 'audio' | 'graphic'
  source_platform: string
  source_url: string
  creator: string
  license_name: string
  license_url: string
  attribution_required: boolean
  duration_sec?: number | null
  width?: number | null
  height?: number | null
  orientation: string
  file_path: string
  preview_url?: string | null
  download_date?: string | null
}

export interface SceneItem {
  id: number
  script_id: number
  scene_number: number
  narration_text: string
  visual_description: string
  search_keywords: string[]
  footage_category: string
  estimated_duration_sec: number
  transition_type: string
  caption_text: string
  video_prompt?: string
  graphics_instructions: Record<string, string | null>
  selected_asset_id?: number | null
  selected_asset?: {
    id: number
    title: string
    media_type: string
    source_platform: string
    license_name: string
    file_path: string
  } | null
}

export interface ScriptItem {
  id: number
  topic_id: number
  topic_title?: string | null
  channel_id?: number | null
  channel_name?: string | null
  channel_accent?: string | null
  version: number
  hook: string
  introduction: string
  main_explanation: string
  supporting_facts: string
  conclusion: string
  cta: string
  full_text: string
  word_count: number
  estimated_duration_sec: number
  target_duration_sec: number
  source_mode: string
  status: string
  scenes_count: number
  scenes?: SceneItem[]
  updated_at?: string | null
}

export interface VideoItem {
  id: number
  title: string
  channel_id?: number | null
  channel_name?: string | null
  channel_accent?: string | null
  topic_id?: number | null
  topic_title?: string | null
  script_id?: number | null
  editing_style: string
  caption_style: string
  status: string
  duration_sec?: number | null
  width: number
  height: number
  fps: number
  voiceover_url?: string | null
  output_url?: string | null
  output_path?: string | null
  captions_path?: string | null
  error_message?: string | null
  metadata?: {
    title_options: string[]
    recommended_title: string
    description: string
    hashtags: string[]
    search_keywords: string[]
    category: string
    pinned_comment: string
    cover_text: string
  } | null
  asset_licenses: Array<{
    scene_number: number
    asset_id: number
    title: string
    source_platform: string
    source_url: string
    creator: string
    license_name: string
    attribution_required: boolean
  }>
  updated_at?: string | null
}

export interface EnvironmentStatus {
  ffmpeg: { available: boolean; path?: string | null; version?: string | null; source?: string | null }
  ffprobe: { available: boolean; path?: string | null; note?: string | null }
  piper_tts: { available: boolean; path?: string | null; note?: string | null }
  edge_tts: { available: boolean; note?: string | null }
  pillow: { available: boolean }
}

export interface ChannelSummary {
  id: number
  slug: string
  name: string
  category: string
  description?: string
  accent_color: string
  primary_font?: string
  caption_style?: string
  editing_style: string
  transition_style?: string
  pacing?: string
  music_preference?: string
  script_style?: string
  seo_preferences?: Record<string, unknown>
  voice_profile_id?: number | null
  weekly_target: number
  is_enabled: boolean
  topics_count: number
  videos_produced: number
  videos_approved: number
  videos_pending: number
}

export interface DashboardResponse {
  metrics: {
    total_channels: number
    enabled_channels: number
    total_topics: number
    pending_topics: number
    total_scripts: number
    total_assets: number
    total_videos: number
    awaiting_approval: number
    approved_videos: number
    rejected_videos: number
    rendering_videos: number
    failed_jobs: number
    total_batches: number
    monthly_production_target: number
  }
  channels: ChannelSummary[]
  recent_activity: Array<{
    type: string
    id: number
    title: string
    subtitle: string
    status: string
    timestamp: string | null
  }>
  environment: EnvironmentStatus
}

export interface Topic {
  id: number
  channel_id: number
  channel_name?: string | null
  channel_accent?: string | null
  title: string
  description: string
  research_notes: string
  status: 'pending' | 'researched' | 'scripted' | 'completed' | 'rejected'
  priority: number
  created_at: string
  updated_at: string
}

export interface SettingsResponse {
  settings: Record<string, unknown>
  secrets_configured: Record<string, boolean>
  environment: EnvironmentStatus
  paths: { database: string; storage: string }
  voice_profiles: Array<{
    id: number
    name: string
    provider: string
    voice_id: string
    language: string
    speed: number
    description: string
    is_default: boolean
  }>
  caption_styles: Array<{
    id: number
    style_key: string
    name: string
    font_family: string
    font_size: number
    primary_color: string
    highlight_color: string
    position: string
    animation: string
  }>
}
