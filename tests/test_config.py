import os
import unittest
from unittest.mock import patch

from ai_video_generator.config import load_settings


class SettingsTests(unittest.TestCase):
    def test_requires_all_provider_endpoints(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "TEXT_API_URL"):
                load_settings()

    def test_rejects_non_https_provider_urls(self):
        with patch.dict(
            os.environ,
            {
                "TEXT_API_URL": "http://text.example/api",
                "VIDEO_API_URL": "https://video.example/api",
                "VOICE_API_URL": "https://voice.example/api",
                "MUSIC_API_URL": "https://music.example/api",
            },
            clear=True,
        ):
            with self.assertRaisesRegex(ValueError, "TEXT_API_URL"):
                load_settings()

    def test_loads_endpoints_and_timeout(self):
        with patch.dict(
            os.environ,
            {
                "TEXT_API_URL": "https://text.example/api",
                "VIDEO_API_URL": "https://video.example/api",
                "VOICE_API_URL": "https://voice.example/api",
                "MUSIC_API_URL": "https://music.example/api",
                "TEXT_API_KEY": "unit-test",
                "API_TIMEOUT_SECONDS": "42",
            },
            clear=True,
        ):
            settings = load_settings()

        self.assertEqual(settings.text_api_key, "unit-test")
        self.assertEqual(settings.api_timeout_seconds, 42)


if __name__ == "__main__":
    unittest.main()
