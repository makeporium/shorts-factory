from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Boolean,
    Float,
    DateTime,
    ForeignKey,
    JSON,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import relationship
from app.database.session import Base


def utcnow():
    return datetime.now(timezone.utc)


class Channel(Base):
    __tablename__ = "channels"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(120), unique=True, nullable=False, index=True)
    name = Column(String(160), nullable=False)
    category = Column(String(120), nullable=False)
    description = Column(Text, default="")
    logo_path = Column(String(500), nullable=True)

    # Visual identity & production rules
    accent_color = Column(String(20), default="#F59E0B")
    primary_font = Column(String(80), default="Inter")
    caption_style = Column(String(80), default="clean_documentary")
    editing_style = Column(String(80), default="cinematic_documentary")
    transition_style = Column(String(80), default="cross_dissolve")
    pacing = Column(String(40), default="measured")
    music_preference = Column(String(120), default="subtle_documentary")
    script_style = Column(Text, default="")
    seo_preferences = Column(JSON, default=dict)
    voice_profile_id = Column(Integer, ForeignKey("voice_profiles.id", ondelete="SET NULL"), nullable=True)

    weekly_target = Column(Integer, default=3)
    is_enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    topics = relationship("Topic", back_populates="channel", cascade="all, delete-orphan")
    batches = relationship("ProductionBatch", back_populates="channel")
    videos = relationship("Video", back_populates="channel")
    voice_profile = relationship("VoiceProfile", foreign_keys=[voice_profile_id])


class Topic(Base):
    __tablename__ = "topics"
    __table_args__ = (
        UniqueConstraint("channel_id", "normalized_title", name="uq_topic_channel_title"),
        Index("ix_topics_channel_status", "channel_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    channel_id = Column(Integer, ForeignKey("channels.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(260), nullable=False)
    normalized_title = Column(String(260), nullable=False, index=True)
    description = Column(Text, default="")
    research_notes = Column(Text, default="")
    status = Column(String(40), default="pending", nullable=False, index=True)
    # pending | researched | scripted | completed | rejected
    priority = Column(Integer, default=2)  # 1=high, 2=normal, 3=low
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    channel = relationship("Channel", back_populates="topics")
    research_sources = relationship("ResearchSource", back_populates="topic", cascade="all, delete-orphan")
    scripts = relationship("Script", back_populates="topic", cascade="all, delete-orphan")
    jobs = relationship("ProductionJob", back_populates="topic")
    videos = relationship("Video", back_populates="topic")


class ResearchSource(Base):
    __tablename__ = "research_sources"

    id = Column(Integer, primary_key=True, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    script_id = Column(Integer, ForeignKey("scripts.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(260), default="")
    url = Column(String(1000), nullable=False)
    notes = Column(Text, default="")
    verified = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    topic = relationship("Topic", back_populates="research_sources")
    script = relationship("Script", back_populates="sources")


class Script(Base):
    __tablename__ = "scripts"

    id = Column(Integer, primary_key=True, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True)
    version = Column(Integer, default=1, nullable=False)
    hook = Column(Text, default="")
    introduction = Column(Text, default="")
    main_explanation = Column(Text, default="")
    supporting_facts = Column(Text, default="")
    conclusion = Column(Text, default="")
    cta = Column(Text, default="")
    full_text = Column(Text, default="")
    word_count = Column(Integer, default=0)
    estimated_duration_sec = Column(Float, default=0.0)
    target_duration_sec = Column(Integer, default=45)
    source_mode = Column(String(40), default="manual")  # manual | pasted_llm | local_llm
    status = Column(String(40), default="draft", nullable=False, index=True)  # draft | approved | archived
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    topic = relationship("Topic", back_populates="scripts")
    sources = relationship("ResearchSource", back_populates="script")
    scenes = relationship("Scene", back_populates="script", cascade="all, delete-orphan", order_by="Scene.scene_number")
    videos = relationship("Video", back_populates="script")


class VoiceProfile(Base):
    __tablename__ = "voice_profiles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)
    provider = Column(String(40), default="manual_import", nullable=False)  # piper | edge_tts | manual_import
    voice_id = Column(String(160), default="")
    language = Column(String(20), default="en")
    speed = Column(Float, default=1.0)
    description = Column(Text, default="")
    is_default = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class CaptionConfiguration(Base):
    __tablename__ = "caption_configurations"

    id = Column(Integer, primary_key=True, index=True)
    style_key = Column(String(80), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    font_family = Column(String(80), default="Inter")
    font_size = Column(Integer, default=52)
    primary_color = Column(String(20), default="#FFFFFF")
    highlight_color = Column(String(20), default="#F59E0B")
    outline_color = Column(String(20), default="#000000")
    outline_width = Column(Integer, default=3)
    background_box = Column(Boolean, default=False)
    position = Column(String(40), default="lower_third")
    animation = Column(String(40), default="fade_in")
    safe_margin_bottom = Column(Integer, default=240)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ProductionBatch(Base):
    __tablename__ = "production_batches"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(160), nullable=False)
    channel_id = Column(Integer, ForeignKey("channels.id", ondelete="SET NULL"), nullable=True, index=True)
    target_duration_sec = Column(Integer, default=45)
    voice_profile_id = Column(Integer, ForeignKey("voice_profiles.id", ondelete="SET NULL"), nullable=True)
    caption_style = Column(String(80), default="clean_documentary")
    editing_style = Column(String(80), default="cinematic_documentary")
    max_concurrency = Column(Integer, default=1)
    status = Column(String(40), default="pending", nullable=False, index=True)
    # pending | running | paused | completed | completed_with_errors | cancelled
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    channel = relationship("Channel", back_populates="batches")
    jobs = relationship("ProductionJob", back_populates="batch", cascade="all, delete-orphan")


class ProductionJob(Base):
    __tablename__ = "production_jobs"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("production_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="SET NULL"), nullable=True, index=True)
    status = Column(String(40), default="queued", nullable=False, index=True)
    # queued | running | completed | failed | paused | cancelled
    current_stage = Column(String(60), default="research")
    stage_states = Column(JSON, default=dict)
    progress = Column(Float, default=0.0)
    retry_count = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    batch = relationship("ProductionBatch", back_populates="jobs")
    topic = relationship("Topic", back_populates="jobs")
    video = relationship("Video", foreign_keys=[video_id])


class StockAsset(Base):
    __tablename__ = "stock_assets"

    id = Column(Integer, primary_key=True, index=True)
    asset_uid = Column(String(80), unique=True, nullable=False, index=True)
    title = Column(String(260), default="")
    file_path = Column(String(1000), nullable=False)
    media_type = Column(String(20), default="video", nullable=False)  # video | image | audio | graphic
    source_platform = Column(String(80), default="manual", nullable=False)  # pexels | pixabay | wikimedia | manual | generated_graphic
    source_url = Column(String(1000), default="")
    creator = Column(String(200), default="")
    license_name = Column(String(160), default="Unspecified — verify before publishing")
    license_url = Column(String(1000), default="")
    attribution_required = Column(Boolean, default=False)
    duration_sec = Column(Float, nullable=True)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    orientation = Column(String(20), default="unknown")  # portrait | landscape | square | unknown
    tags = Column(JSON, default=list)
    download_date = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    usages = relationship("AssetUsage", back_populates="asset", cascade="all, delete-orphan")


class Scene(Base):
    __tablename__ = "scenes"

    id = Column(Integer, primary_key=True, index=True)
    script_id = Column(Integer, ForeignKey("scripts.id", ondelete="CASCADE"), nullable=False, index=True)
    scene_number = Column(Integer, nullable=False)
    narration_text = Column(Text, default="")
    visual_description = Column(Text, default="")
    search_keywords = Column(JSON, default=list)
    footage_category = Column(String(80), default="documentary")
    estimated_duration_sec = Column(Float, default=5.0)
    transition_type = Column(String(40), default="cross_dissolve")  # cut | fade | cross_dissolve | zoom | slide
    caption_text = Column(Text, default="")
    graphics_instructions = Column(JSON, default=dict)
    selected_asset_id = Column(Integer, ForeignKey("stock_assets.id", ondelete="SET NULL"), nullable=True)
    relevance_score = Column(Float, nullable=True)

    script = relationship("Script", back_populates="scenes")
    selected_asset = relationship("StockAsset", foreign_keys=[selected_asset_id])


class Video(Base):
    __tablename__ = "videos"

    id = Column(Integer, primary_key=True, index=True)
    channel_id = Column(Integer, ForeignKey("channels.id", ondelete="SET NULL"), nullable=True, index=True)
    topic_id = Column(Integer, ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True)
    script_id = Column(Integer, ForeignKey("scripts.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(260), default="Untitled Short")
    editing_style = Column(String(80), default="cinematic_documentary")
    caption_style = Column(String(80), default="clean_documentary")
    voiceover_path = Column(String(1000), nullable=True)
    captions_path = Column(String(1000), nullable=True)
    music_path = Column(String(1000), nullable=True)
    output_path = Column(String(1000), nullable=True)
    thumbnail_path = Column(String(1000), nullable=True)
    duration_sec = Column(Float, nullable=True)
    width = Column(Integer, default=1080)
    height = Column(Integer, default=1920)
    fps = Column(Integer, default=30)
    status = Column(String(40), default="draft", nullable=False, index=True)
    # draft | rendering | awaiting_approval | approved | rejected | exported | failed
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    channel = relationship("Channel", back_populates="videos")
    topic = relationship("Topic", back_populates="videos")
    script = relationship("Script", back_populates="videos")
    metadata_record = relationship("VideoMetadata", back_populates="video", uselist=False, cascade="all, delete-orphan")
    approvals = relationship("Approval", back_populates="video", cascade="all, delete-orphan")
    rendering_tasks = relationship("RenderingTask", back_populates="video", cascade="all, delete-orphan")
    asset_usages = relationship("AssetUsage", back_populates="video", cascade="all, delete-orphan")


class AssetUsage(Base):
    __tablename__ = "asset_usages"

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(Integer, ForeignKey("stock_assets.id", ondelete="CASCADE"), nullable=False, index=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True)
    scene_id = Column(Integer, ForeignKey("scenes.id", ondelete="SET NULL"), nullable=True)
    used_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    asset = relationship("StockAsset", back_populates="usages")
    video = relationship("Video", back_populates="asset_usages")


class VideoMetadata(Base):
    __tablename__ = "video_metadata"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), unique=True, nullable=False)
    title_options = Column(JSON, default=list)
    recommended_title = Column(String(260), default="")
    description = Column(Text, default="")
    hashtags = Column(JSON, default=list)
    search_keywords = Column(JSON, default=list)
    category = Column(String(120), default="Education")
    pinned_comment = Column(Text, default="")
    cover_text = Column(String(120), default="")
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    video = relationship("Video", back_populates="metadata_record")


class Approval(Base):
    __tablename__ = "approvals"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True)
    decision = Column(String(40), nullable=False)  # approved | rejected | changes_requested
    reviewer_note = Column(Text, default="")
    quality_errors = Column(JSON, default=list)
    quality_warnings = Column(JSON, default=list)
    decided_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    video = relationship("Video", back_populates="approvals")


class RenderingTask(Base):
    __tablename__ = "rendering_tasks"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(40), default="queued", nullable=False, index=True)
    # queued | running | completed | failed
    progress = Column(Float, default=0.0)
    ffmpeg_command = Column(Text, default="")
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    video = relationship("Video", back_populates="rendering_tasks")


class ApplicationSettings(Base):
    __tablename__ = "application_settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(120), unique=True, nullable=False, index=True)
    value = Column(JSON, default=dict)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AnalyticsSnapshot(Base):
    """Future-ready table for YouTube Data API metrics (empty until configured)."""
    __tablename__ = "analytics_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True)
    views = Column(Integer, default=0)
    likes = Column(Integer, default=0)
    comments = Column(Integer, default=0)
    subscribers_gained = Column(Integer, default=0)
    avg_view_duration_sec = Column(Float, default=0.0)
    viewed_vs_swiped_pct = Column(Float, default=0.0)
    retention_curve = Column(JSON, default=list)
    captured_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
