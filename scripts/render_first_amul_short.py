"""End-to-end Milestone 1 / Phase 2 render test:
Topic: How Amul Became India's Dairy Giant
Channel: Business & Money Stories
Produces a real 1080x1920, 30 FPS, H.264/AAC MP4 using Shorts Factory's pipeline.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.database.session import Base, engine, SessionLocal
from app.database.seed import seed_database
from app.models.entities import Topic, Channel, Script, VoiceProfile
from app.api.scripts import create_script, ScriptCreate, approve_script, plan_scenes
from app.api.assets import generate_scene_card
from app.api.videos import create_video_project, VideoCreate, generate_video_voice, VoiceGenRequest, render_video, generate_video_seo


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)

        topic = db.query(Topic).filter(Topic.title.ilike("%Amul%")).first()
        if not topic:
            ch = db.query(Channel).filter_by(slug="business-money-stories").first()
            topic = Topic(
                channel_id=ch.id,
                title="How Amul Became India's Dairy Giant",
                normalized_title="how amul became india's dairy giant",
                description="Documentary Short on the 1946 Anand cooperative movement and Operation Flood.",
                status="pending",
            )
            db.add(topic)
            db.commit()
            db.refresh(topic)

        # Clean existing script for repeatable test only if needed
        existing = db.query(Script).filter_by(topic_id=topic.id).first()
        if existing:
            script_id = existing.id
            print(f"Using existing Script #{script_id}")
        else:
            s = create_script(
                ScriptCreate(
                    topic_id=topic.id,
                    hook="In 1946, dairy farmers in a small Gujarat town were losing money to middlemen every single day.",
                    introduction="Instead of accepting low prices, they stopped supplying milk to private traders and formed their own cooperative in Anand.",
                    main_explanation="Led by Tribhuvandas Patel, the cooperative cut out middlemen and returned profits straight to farmers. Soon, engineer Verghese Kurien joined and helped scale milk processing into a reliable national brand: Amul.",
                    supporting_facts="By 1970, India launched Operation Flood based on the Anand model, turning a milk-scarce nation into the world's largest milk producer.",
                    conclusion="Amul proved that millions of small farmers, organized together, could compete with giant global corporations.",
                    cta="Follow for more real business stories.",
                    target_duration_sec=50,
                    source_mode="manual",
                ),
                db,
            )
            script_id = s["id"]
            print(f"Created Script #{script_id}: {s['word_count']} words, est {s['estimated_duration_sec']}s")

        approve_script(script_id, db)
        planned = plan_scenes(script_id, db)
        print(f"Planned {len(planned['scenes'])} scenes:")
        for sc in planned["scenes"]:
            card = generate_scene_card(sc["id"], db)
            print(f"  Scene {sc['scene_number']}: ~{sc['estimated_duration_sec']}s [{sc['transition_type']}] -> {card['title']}")

        vid = create_video_project(VideoCreate(script_id=script_id), db)
        video_id = vid["id"]
        print(f"Created Video Project #{video_id}")

        vp = db.query(VoiceProfile).filter_by(voice_id="en-IN-PrabhatNeural").first()
        voice_res = generate_video_voice(
            video_id,
            VoiceGenRequest(voice_profile_id=vp.id if vp else None, speed=1.0),
            db,
        )
        print(
            f"Voice generated: {voice_res['voice']['duration_sec']}s "
            f"({voice_res['voice']['word_timestamps']} word timestamps, {voice_res['captions_count']} caption cues)"
        )

        generate_video_seo(video_id, db)
        print("SEO metadata generated.")

        render_res = render_video(video_id, db)
        specs = render_res["specs"]
        print("\n=== RENDER COMPLETE ===")
        print(f"Output MP4 : {render_res['video']['output_path']}")
        print(f"Resolution : {specs.get('width')}x{specs.get('height')}")
        print(f"FPS        : {specs.get('fps')}")
        print(f"Duration   : {specs.get('duration_sec')}s")
        print(f"Video Codec: {specs.get('video_codec')}")
        print(f"Audio Codec: {specs.get('audio_codec')} (has_audio={specs.get('has_audio')})")
        print(f"File Size  : {specs.get('size_bytes', 0) / (1024 * 1024):.2f} MB")
        print(f"Status     : {render_res['video']['status']}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
