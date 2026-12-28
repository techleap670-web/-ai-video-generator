import json
import subprocess
from pathlib import Path

from ai_video_generator.planner import Scene
from ai_video_generator.providers import ProviderError

WIDTH = 1080
HEIGHT = 1920
FPS = 30
TRANSITION_SECONDS = 0.35


def probe_media(path: Path) -> dict:
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_streams", "-show_format",
                "-of", "json", str(path),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        raise ProviderError("FFprobe is not installed or is not on PATH.") from None
    if result.returncode != 0:
        raise ProviderError(f"FFprobe could not read media file {path.name}.")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        raise ProviderError(f"FFprobe returned invalid metadata for {path.name}.") from None


def _duration(media: dict, name: str) -> float:
    try:
        duration = float(media["format"]["duration"])
    except (KeyError, TypeError, ValueError):
        raise ProviderError(f"Could not determine the duration of {name}.") from None
    if duration <= 0:
        raise ProviderError(f"{name} has an invalid duration.")
    return duration


def audio_duration(path: Path) -> float:
    media = probe_media(path)
    if not any(stream.get("codec_type") == "audio" for stream in media.get("streams", [])):
        raise ProviderError(f"Generated voiceover {path.name} contains no audio stream.")
    return _duration(media, path.name)


def _srt_time(seconds: float) -> str:
    milliseconds = round(seconds * 1000)
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{milliseconds:03}"


def _write_subtitles(scenes: list[Scene], durations: list[float], path: Path) -> None:
    start = 0.0
    entries = []
    for index, (scene, duration) in enumerate(zip(scenes, durations), start=1):
        end = start + duration
        caption = " ".join(
            scene.caption.replace("-->", " - ").replace("\r", " ").split()
        )
        if not caption or len(caption) > 160:
            raise ProviderError(
                f"Scene {index} caption must contain 1 to 160 characters."
            )
        entries.append(
            f"{index}\n{_srt_time(start)} --> {_srt_time(end)}\n{caption}\n"
        )
        start = end
    path.write_text("\n".join(entries), encoding="utf-8")


def render_video(
    scenes: list[Scene],
    video_paths: list[Path],
    voice_paths: list[Path],
    music_path: Path,
    output_path: Path,
) -> None:
    if not scenes or len(scenes) != len(video_paths) or len(scenes) != len(voice_paths):
        raise ProviderError("The plan and generated scene media counts do not match.")

    voice_durations = []
    for index, (video_path, voice_path) in enumerate(
        zip(video_paths, voice_paths), start=1
    ):
        video = probe_media(video_path)
        voice = probe_media(voice_path)
        if not any(stream.get("codec_type") == "video" for stream in video.get("streams", [])):
            raise ProviderError(f"Generated scene {index} contains no video stream.")
        if not any(stream.get("codec_type") == "audio" for stream in voice.get("streams", [])):
            raise ProviderError(f"Generated voiceover {index} contains no audio stream.")
        video_duration = _duration(video, video_path.name)
        voice_duration = _duration(voice, voice_path.name)
        if video_duration + 0.1 < voice_duration:
            raise ProviderError(
                f"Generated scene {index} is shorter than its voiceover "
                f"({video_duration:.1f}s vs {voice_duration:.1f}s); no output was rendered."
            )
        voice_durations.append(voice_duration)

    total_duration = sum(voice_durations)
    if total_duration > 180:
        raise ProviderError("Generated voiceovers exceed the 180-second output limit.")

    music = probe_media(music_path)
    if not any(stream.get("codec_type") == "audio" for stream in music.get("streams", [])):
        raise ProviderError("Generated background music contains no audio stream.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    subtitles_path = output_path.parent / "captions.srt"
    _write_subtitles(scenes, voice_durations, subtitles_path)

    inputs = []
    for path in video_paths:
        inputs.extend(["-i", str(path)])
    for path in voice_paths:
        inputs.extend(["-i", str(path)])
    music_index = len(video_paths) + len(voice_paths)
    inputs.extend(["-stream_loop", "-1", "-i", str(music_path)])

    filters = []
    for index, duration in enumerate(voice_durations):
        filters.append(
            f"[{index}:v]trim=duration={duration:.3f},setpts=PTS-STARTPTS,"
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},fps={FPS},setsar=1,"
            f"tpad=stop_mode=clone:stop_duration={TRANSITION_SECONDS},"
            f"format=yuv420p[v{index}]"
        )
        filters.append(
            f"[{len(video_paths) + index}:a]aresample=48000,"
            f"aformat=sample_fmts=fltp:channel_layouts=stereo[a{index}]"
        )

    current_video = "v0"
    elapsed = voice_durations[0]
    for index in range(1, len(video_paths)):
        next_video = f"vx{index}"
        filters.append(
            f"[{current_video}][v{index}]xfade=transition=fade:"
            f"duration={TRANSITION_SECONDS}:offset={elapsed:.3f}[{next_video}]"
        )
        current_video = next_video
        elapsed += voice_durations[index]

    if len(video_paths) > 1:
        filters.append(
            f"[{current_video}]trim=duration={sum(voice_durations):.3f},"
            "setpts=PTS-STARTPTS[vjoined]"
        )
        current_video = "vjoined"

    voice_labels = "".join(f"[a{index}]" for index in range(len(voice_paths)))
    filters.append(
        f"{voice_labels}concat=n={len(voice_paths)}:v=0:a=1[voice]"
    )
    filters.append(
        f"[{music_index}:a]aresample=48000,aformat=sample_fmts=fltp:"
        "channel_layouts=stereo,volume=0.18[music]"
    )
    filters.append(
        "[voice][music]amix=inputs=2:duration=first:dropout_transition=2,"
        "loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
    )
    filters.append(
        f"[{current_video}]subtitles=captions.srt:"
        "force_style='FontName=DejaVu Sans,FontSize=48,Outline=3,"
        "Shadow=1,Alignment=2,MarginV=220'[vout]"
    )

    try:
        result = subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                *inputs,
                "-filter_complex", ";".join(filters),
                "-map", "[vout]", "-map", "[aout]",
                "-t", f"{total_duration:.3f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-pix_fmt", "yuv420p", "-r", str(FPS),
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                str(output_path),
            ],
            cwd=output_path.parent,
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        raise ProviderError("FFmpeg is not installed or is not on PATH.") from None
    if result.returncode != 0:
        output_path.unlink(missing_ok=True)
        detail = result.stderr.strip().splitlines()
        summary = "\n".join(detail[-12:]) if detail else "Unknown FFmpeg error."
        raise ProviderError(f"FFmpeg rendering failed:\n{summary}")

    try:
        rendered = probe_media(output_path)
    except ProviderError:
        output_path.unlink(missing_ok=True)
        raise
    streams = rendered.get("streams", [])
    video_stream = next(
        (stream for stream in streams if stream.get("codec_type") == "video"), None
    )
    if not video_stream or (video_stream.get("width"), video_stream.get("height")) != (
        WIDTH, HEIGHT
    ):
        output_path.unlink(missing_ok=True)
        raise ProviderError("Rendered video failed the 1080x1920 output check.")
    rendered_duration = _duration(rendered, output_path.name)
    if abs(rendered_duration - total_duration) > 1:
        output_path.unlink(missing_ok=True)
        raise ProviderError("Rendered video duration does not match the generated voiceovers.")
    if not any(stream.get("codec_type") == "audio" for stream in streams):
        output_path.unlink(missing_ok=True)
        raise ProviderError("Rendered video has no audio stream.")
