import os
from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True)
class Settings:
    text_api_url: str
    text_api_key: str
    video_api_url: str
    video_api_key: str
    voice_api_url: str
    voice_api_key: str
    music_api_url: str
    music_api_key: str
    api_timeout_seconds: int


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"Required environment variable {name} is not set.")
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(f"{name} must be an absolute HTTPS URL.")
    return value


def load_settings() -> Settings:
    try:
        timeout = int(os.environ.get("API_TIMEOUT_SECONDS", "300"))
    except ValueError as error:
        raise ValueError("API_TIMEOUT_SECONDS must be a positive integer.") from error
    if timeout < 1:
        raise ValueError("API_TIMEOUT_SECONDS must be a positive integer.")

    return Settings(
        text_api_url=_required("TEXT_API_URL"),
        text_api_key=os.environ.get("TEXT_API_KEY", ""),
        video_api_url=_required("VIDEO_API_URL"),
        video_api_key=os.environ.get("VIDEO_API_KEY", ""),
        voice_api_url=_required("VOICE_API_URL"),
        voice_api_key=os.environ.get("VOICE_API_KEY", ""),
        music_api_url=_required("MUSIC_API_URL"),
        music_api_key=os.environ.get("MUSIC_API_KEY", ""),
        api_timeout_seconds=timeout,
    )
