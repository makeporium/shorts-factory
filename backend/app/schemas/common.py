from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class VoiceProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    provider: str
    voice_id: str
    language: str
    speed: float
    description: str
    is_default: bool


class ChannelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    slug: str
    name: str
    category: str
    description: str
    logo_path: Optional[str] = None
    accent_color: str
    primary_font: str
    caption_style: str
    editing_style: str
    transition_style: str
    pacing: str
    music_preference: str
    script_style: str
    seo_preferences: Dict[str, Any] = Field(default_factory=dict)
    voice_profile_id: Optional[int] = None
    weekly_target: int
    is_enabled: bool
    created_at: datetime
    updated_at: datetime
    # Aggregated real DB counts
    videos_produced: int = 0
    videos_approved: int = 0
    videos_pending: int = 0
    topics_count: int = 0


class ChannelUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    accent_color: Optional[str] = None
    primary_font: Optional[str] = None
    caption_style: Optional[str] = None
    editing_style: Optional[str] = None
    transition_style: Optional[str] = None
    pacing: Optional[str] = None
    music_preference: Optional[str] = None
    script_style: Optional[str] = None
    seo_preferences: Optional[Dict[str, Any]] = None
    voice_profile_id: Optional[int] = None
    weekly_target: Optional[int] = Field(default=None, ge=1, le=50)
    is_enabled: Optional[bool] = None


class TopicCreate(BaseModel):
    channel_id: int
    title: str = Field(min_length=3, max_length=260)
    description: str = ""
    research_notes: str = ""
    status: str = "pending"
    priority: int = Field(default=2, ge=1, le=3)


class TopicBulkCreate(BaseModel):
    channel_id: int
    titles: List[str]
    description: str = ""
    priority: int = Field(default=2, ge=1, le=3)


class TopicUpdate(BaseModel):
    channel_id: Optional[int] = None
    title: Optional[str] = Field(default=None, min_length=3, max_length=260)
    description: Optional[str] = None
    research_notes: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[int] = Field(default=None, ge=1, le=3)


class TopicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    channel_id: int
    channel_name: Optional[str] = None
    channel_accent: Optional[str] = None
    title: str
    description: str
    research_notes: str
    status: str
    priority: int
    created_at: datetime
    updated_at: datetime


class SettingsUpdate(BaseModel):
    settings: Dict[str, Any] = Field(default_factory=dict)
    secrets: Dict[str, Optional[str]] = Field(default_factory=dict)


class CaptionStyleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    style_key: str
    name: str
    font_family: str
    font_size: int
    primary_color: str
    highlight_color: str
    outline_color: str
    outline_width: int
    background_box: bool
    position: str
    animation: str
    safe_margin_bottom: int
