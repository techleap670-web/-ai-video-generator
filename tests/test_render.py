import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_video_generator.planner import Scene
from ai_video_generator.providers import ProviderError
from ai_video_generator.render import (
    _write_subtitles,
    audio_duration,
    render_video,
)


class RenderTests(unittest.TestCase):
    @patch("ai_video_generator.render.probe_media")
    def test_audio_duration_requires_an_audio_stream(self, probe_media):
        probe_media.return_value = {
            "streams": [{"codec_type": "audio"}],
            "format": {"duration": "4.5"},
        }

        self.assertEqual(audio_duration(Path("voice.mp3")), 4.5)

        probe_media.return_value["streams"] = [{"codec_type": "video"}]
        with self.assertRaisesRegex(ProviderError, "no audio stream"):
            audio_duration(Path("voice.mp3"))

    def test_subtitles_escape_timing_delimiters_and_newlines(self):
        scene = Scene(
            narration="Narration",
            visual_prompt="Visual",
            caption="First line --> second line\nthird line",
            duration_seconds=5,
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "captions.srt"
            _write_subtitles([scene], [5], path)
            text = path.read_text(encoding="utf-8")

        self.assertIn("00:00:00,000 --> 00:00:05,000", text)
        self.assertIn("First line - second line third line", text)

    def test_subtitles_reject_empty_caption(self):
        scene = Scene("Narration", "Visual", " \n ", 5)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "captions.srt"
            with self.assertRaisesRegex(ProviderError, "caption"):
                _write_subtitles([scene], [5], path)

    @patch("ai_video_generator.render.subprocess.run")
    @patch("ai_video_generator.render.probe_media")
    def test_invalid_final_video_is_removed(self, probe_media, run):
        scene = Scene("Narration", "Visual", "Caption", 4)

        def media_for(path):
            if path.name == "scene.mp4":
                return {"streams": [{"codec_type": "video"}], "format": {"duration": "5"}}
            if path.name == "voice.mp3":
                return {"streams": [{"codec_type": "audio"}], "format": {"duration": "4"}}
            if path.name == "music.mp3":
                return {"streams": [{"codec_type": "audio"}], "format": {"duration": "4"}}
            return {
                "streams": [
                    {"codec_type": "video", "width": 720, "height": 1280},
                    {"codec_type": "audio"},
                ],
                "format": {"duration": "4"},
            }

        probe_media.side_effect = lambda path: media_for(Path(path))

        def create_invalid_output(command, **_kwargs):
            Path(command[-1]).write_bytes(b"invalid output fixture")
            return type("CompletedProcess", (), {"returncode": 0, "stderr": ""})()

        run.side_effect = create_invalid_output

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "final-video.mp4"
            with self.assertRaisesRegex(ProviderError, "1080x1920"):
                render_video(
                    [scene],
                    [root / "scene.mp4"],
                    [root / "voice.mp3"],
                    root / "music.mp3",
                    output,
                )
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
