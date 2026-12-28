from dataclasses import dataclass

from ai_video_generator.config import Settings
from ai_video_generator.providers import ProviderError, post_json


@dataclass(frozen=True)
class Scene:
    narration: str
    visual_prompt: str
    caption: str
    duration_seconds: int


@dataclass(frozen=True)
class VideoPlan:
    title: str
    hook: str
    scenes: list[Scene]


def create_plan(
    settings: Settings, topic: str, audience: str, duration_seconds: int
) -> VideoPlan:
    result = post_json(
        settings.text_api_url,
        settings.text_api_key,
        {
            "task": "create_short_video_plan",
            "topic": topic,
            "audience": audience,
            "target_duration_seconds": duration_seconds,
            "aspect_ratio": "9:16",
            "instructions": (
                "Create a unique, engaging vertical-video concept with a strong "
                "opening hook. Include the hook verbatim in the first scene's "
                "narration. Do not claim a topic is currently trending unless "
                "reliable trend evidence is provided. Return the required JSON fields."
            ),
            "response_schema": {
                "title": "string",
                "hook": "string",
                "scenes": [
                    {
                        "narration": "string",
                        "visual_prompt": "string",
                        "caption": "string",
                        "duration_seconds": "integer",
                    }
                ],
            },
        },
        settings.api_timeout_seconds,
    )

    title = result.get("title")
    hook = result.get("hook")
    scenes_data = result.get("scenes")
    if not isinstance(title, str) or not title.strip():
        raise ProviderError("Text provider response must include a non-empty title.")
    if not isinstance(hook, str) or not hook.strip():
        raise ProviderError("Text provider response must include a non-empty hook.")
    if not isinstance(scenes_data, list) or not 1 <= len(scenes_data) <= 12:
        raise ProviderError("Text provider must return between 1 and 12 scenes.")

    scenes = []
    for index, data in enumerate(scenes_data, start=1):
        if not isinstance(data, dict):
            raise ProviderError(f"Scene {index} must be a JSON object.")
        narration = data.get("narration")
        visual_prompt = data.get("visual_prompt")
        caption = data.get("caption")
        duration = data.get("duration_seconds")
        if not all(isinstance(value, str) and value.strip() for value in (
            narration, visual_prompt, caption
        )):
            raise ProviderError(
                f"Scene {index} must include narration, visual_prompt, and caption."
            )
        if isinstance(duration, bool) or not isinstance(duration, int) or not 2 <= duration <= 45:
            raise ProviderError(f"Scene {index} duration_seconds must be an integer from 2 to 45.")
        scenes.append(Scene(narration, visual_prompt, caption, duration))

    if hook.casefold() not in scenes[0].narration.casefold():
        first_scene = scenes[0]
        scenes[0] = Scene(
            narration=f"{hook} {first_scene.narration}",
            visual_prompt=first_scene.visual_prompt,
            caption=first_scene.caption,
            duration_seconds=first_scene.duration_seconds,
        )

    planned_duration = sum(scene.duration_seconds for scene in scenes)
    if not duration_seconds * 0.75 <= planned_duration <= min(
        180, duration_seconds * 1.25
    ):
        raise ProviderError(
            "Text provider scene durations must total 75%-125% of the requested "
            "duration and cannot exceed 180 seconds."
        )

    return VideoPlan(title=title.strip(), hook=hook.strip(), scenes=scenes)
