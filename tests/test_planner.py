import unittest
from unittest.mock import patch

from ai_video_generator.config import Settings
from ai_video_generator.planner import create_plan
from ai_video_generator.providers import ProviderError


SETTINGS = Settings(
    text_api_url="https://text.example/api",
    text_api_key="",
    video_api_url="https://video.example/api",
    video_api_key="",
    voice_api_url="https://voice.example/api",
    voice_api_key="",
    music_api_url="https://music.example/api",
    music_api_key="",
    api_timeout_seconds=30,
)


class PlannerTests(unittest.TestCase):
    @patch("ai_video_generator.planner.post_json")
    def test_parses_a_valid_plan(self, post_json):
        post_json.return_value = {
            "title": "A small wonder",
            "hook": "What if?",
            "scenes": [
                {
                    "narration": "Look closer.",
                    "visual_prompt": "A macro shot of a leaf.",
                    "caption": "Look closer",
                    "duration_seconds": 24,
                }
            ],
        }

        plan = create_plan(SETTINGS, "Nature", "Everyone", 30)

        self.assertEqual(plan.scenes[0].duration_seconds, 24)
        self.assertEqual(plan.hook, "What if?")
        self.assertTrue(plan.scenes[0].narration.startswith("What if?"))

    @patch("ai_video_generator.planner.post_json")
    def test_rejects_scene_durations_far_from_the_requested_target(self, post_json):
        post_json.return_value = {
            "title": "A title",
            "hook": "A hook",
            "scenes": [
                {
                    "narration": "Text.",
                    "visual_prompt": "A scene.",
                    "caption": "Caption",
                    "duration_seconds": 10,
                }
            ],
        }

        with self.assertRaisesRegex(ProviderError, "75%-125%"):
            create_plan(SETTINGS, "Nature", "Everyone", 30)

    @patch("ai_video_generator.planner.post_json")
    def test_rejects_incomplete_scene_data(self, post_json):
        post_json.return_value = {
            "title": "A title",
            "hook": "A hook",
            "scenes": [{"narration": "Text only"}],
        }

        with self.assertRaisesRegex(ProviderError, "Scene 1"):
            create_plan(SETTINGS, "Nature", "Everyone", 30)


if __name__ == "__main__":
    unittest.main()
