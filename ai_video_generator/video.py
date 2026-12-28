from pathlib import Path

from ai_video_generator.config import Settings
from ai_video_generator.planner import Scene
from ai_video_generator.providers import download_asset, post_json, required_asset_url


def generate_scene(
    settings: Settings,
    scene: Scene,
    index: int,
    destination: Path,
    duration_seconds: int,
) -> Path:
    result = post_json(
        settings.video_api_url,
        settings.video_api_key,
        {
            "prompt": scene.visual_prompt,
            "duration_seconds": duration_seconds,
            "aspect_ratio": "9:16",
            "resolution": "1080x1920",
            "format": "mp4",
            "scene_number": index,
        },
        settings.api_timeout_seconds,
    )
    path = destination / f"scene-{index:02}.mp4"
    download_asset(
        required_asset_url(result, "video_url"), path, settings.api_timeout_seconds
    )
    return path
