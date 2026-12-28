from pathlib import Path

from ai_video_generator.config import Settings
from ai_video_generator.providers import download_asset, post_json, required_asset_url


def generate_music(
    settings: Settings, title: str, duration_seconds: int, destination: Path
) -> Path:
    result = post_json(
        settings.music_api_url,
        settings.music_api_key,
        {
            "prompt": f"Subtle instrumental background music for: {title}",
            "duration_seconds": duration_seconds,
            "format": "mp3",
            "instrumental": True,
        },
        settings.api_timeout_seconds,
    )
    path = destination / "background-music.mp3"
    download_asset(
        required_asset_url(result, "audio_url"), path, settings.api_timeout_seconds
    )
    return path
