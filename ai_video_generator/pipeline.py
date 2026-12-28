import json
import math
from pathlib import Path

from ai_video_generator.config import load_settings
from ai_video_generator.music import generate_music
from ai_video_generator.planner import create_plan
from ai_video_generator.render import audio_duration, render_video
from ai_video_generator.video import generate_scene
from ai_video_generator.voice import generate_voiceover


def run_pipeline(
    topic: str, audience: str, duration_seconds: int, output_dir: Path
) -> Path:
    if not topic.strip():
        raise ValueError("Topic cannot be empty.")
    if not 30 <= duration_seconds <= 180:
        raise ValueError("Target duration must be between 30 and 180 seconds.")

    output_dir = output_dir.resolve()
    settings = load_settings()
    output_dir.mkdir(parents=True, exist_ok=True)
    plan = create_plan(settings, topic.strip(), audience.strip(), duration_seconds)
    (output_dir / "plan.json").write_text(
        json.dumps(
            {
                "title": plan.title,
                "hook": plan.hook,
                "scenes": [scene.__dict__ for scene in plan.scenes],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    voice_paths = []
    for index, scene in enumerate(plan.scenes, start=1):
        voice_paths.append(
            generate_voiceover(settings, scene.narration, index, output_dir)
        )

    voice_durations = [audio_duration(path) for path in voice_paths]
    total_duration = sum(voice_durations)
    if total_duration > 180:
        raise ValueError("Generated voiceovers exceed the 180-second output limit.")

    video_paths = [
        generate_scene(settings, scene, index, output_dir, math.ceil(voice_duration))
        for index, (scene, voice_duration) in enumerate(
            zip(plan.scenes, voice_durations), start=1
        )
    ]
    music_path = generate_music(
        settings, plan.title, math.ceil(total_duration), output_dir
    )
    output_path = output_dir / "final-video.mp4"
    render_video(plan.scenes, video_paths, voice_paths, music_path, output_path)
    return output_path
