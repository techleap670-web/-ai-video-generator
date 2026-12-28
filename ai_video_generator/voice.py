from pathlib import Path

from ai_video_generator.config import Settings
from ai_video_generator.providers import download_asset, post_json, required_asset_url


def generate_voiceover(
    settings: Settings, narration: str, index: int, destination: Path
) -> Path:
    result = post_json(
        settings.voice_api_url,
        settings.voice_api_key,
        {
            "text": narration,
            "format": "mp3",
            "scene_number": index,
            "style": "clear, natural, engaging narration",
        },
        settings.api_timeout_seconds,
    )
    path = destination / f"voice-{index:02}.mp3"
    download_asset(
        required_asset_url(result, "audio_url"), path, settings.api_timeout_seconds
    )
    return path
