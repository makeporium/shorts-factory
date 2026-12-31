import sys
import unittest
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.database.session import Base
from app.database.seed import seed_database
from app.models.entities import Channel, Video, Script, Scene, StockAsset
from app.api.topics import create_topic
from app.schemas.common import TopicCreate
from app.services.scripting.planner import (
    parse_pasted_script,
    assemble_full_text,
    estimate_words_and_duration,
    plan_scenes_from_script,
)
from app.services.footage.matcher import rank_candidates
from app.services.seo.generator import generate_seo_metadata
from app.services.quality.checker import run_quality_checks


class TestShortsFactoryCore(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(bind=self.engine)
        Session = sessionmaker(bind=self.engine, future=True)
        self.db = Session()
        seed_database(self.db)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_five_channels_seeded_idempotently(self):
        seed_database(self.db)
        channels = self.db.query(Channel).all()
        self.assertEqual(len(channels), 5)
        styles = {c.editing_style for c in channels}
        self.assertEqual(len(styles), 5)

    def test_duplicate_topic_blocked_within_same_channel(self):
        ch1, ch2 = self.db.query(Channel).order_by(Channel.id.asc()).limit(2).all()
        create_topic(TopicCreate(channel_id=ch1.id, title="How GPS Works"), self.db)
        with self.assertRaises(HTTPException) as ctx:
            create_topic(TopicCreate(channel_id=ch1.id, title="  how gps works "), self.db)
        self.assertEqual(ctx.exception.status_code, 409)
        # Allowed on a different channel
        other = create_topic(TopicCreate(channel_id=ch2.id, title="How GPS Works"), self.db)
        self.assertEqual(other.channel_id, ch2.id)

    def test_paste_parser_and_scene_planner(self):
        raw = (
            "Hook:\nIn 1946 farmers started a dairy strike in Anand.\n\n"
            "Introduction:\nThey refused unfair pricing from middlemen.\n\n"
            "Conclusion:\nAmul became a global cooperative model."
        )
        sections = parse_pasted_script(raw)
        self.assertIn("1946", sections["hook"])
        full = assemble_full_text(**sections)
        est = estimate_words_and_duration(full)
        self.assertGreater(est["word_count"], 10)
        plan = plan_scenes_from_script(sections, "How Amul Started", editing_style="cinematic_documentary")
        self.assertGreaterEqual(len(plan.scenes), 3)
        self.assertEqual(plan.scenes[0].scene_number, 1)

    def test_footage_matcher_ranks_relevant_portrait_higher(self):
        candidates = [
            {"external_id": "good", "title": "Indian dairy farm Gujarat", "media_type": "image", "height": 1200, "orientation": "portrait"},
            {"external_id": "bad", "title": "Neon city car night", "media_type": "video", "height": 480, "duration_sec": 2, "orientation": "landscape"},
        ]
        ranked = rank_candidates(candidates, "dairy farm in Gujarat", ["dairy", "gujarat"], 5.0)
        self.assertEqual(ranked[0]["external_id"], "good")
        self.assertGreater(ranked[0]["relevance_score"], ranked[1]["relevance_score"])
        self.assertIsNotNone(ranked[1]["warning"])

    def test_seo_generator_uses_topic_and_script(self):
        seo = generate_seo_metadata(
            topic_title="Why Nokia Lost the Smartphone Market",
            script_text="Nokia dominated mobile phones until touchscreens and app ecosystems reshaped the market.",
            channel_name="Business & Money Stories",
        )
        self.assertEqual(len(seo["title_options"]), 3)
        self.assertIn("Nokia", seo["recommended_title"])
        self.assertTrue(len(seo["hashtags"]) >= 3)

    def test_qc_blocks_missing_output_file(self):
        v = Video(title="Unrendered Test", output_path=None)
        qc = run_quality_checks(v)
        self.assertFalse(qc["passed"])
        self.assertTrue(len(qc["errors"]) >= 1)

    def test_qc_blocks_nonexistent_mp4(self):
        v = Video(title="Missing File Test", output_path="/tmp/does_not_exist_12345.mp4")
        qc = run_quality_checks(v)
        self.assertFalse(qc["passed"])
        self.assertIn("missing", qc["errors"][0].lower())


if __name__ == "__main__":
    unittest.main()
