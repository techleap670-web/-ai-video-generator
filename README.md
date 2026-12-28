# AI Video Generator

A manually triggered GitHub Actions pipeline for generating and rendering vertical
short-form videos. It creates a concept and scene script, generates separate video,
voiceover, and music assets through configurable HTTPS JSON endpoints, and uses
FFmpeg to render a subtitled 1080x1920 MP4.

The repository does not bundle a media provider or produce sample/placeholder
media. The pipeline fails clearly until real provider endpoints are configured.
Generated files are uploaded as a workflow artifact (14-day retention); they are
not committed to the repository.

## Configure providers

In the repository's **Settings → Secrets and variables → Actions**, add these
repository variables:

| Variable | Purpose |
| --- | --- |
| `TEXT_API_URL` | HTTPS endpoint that creates a video plan |
| `VIDEO_API_URL` | HTTPS endpoint that generates one scene video |
| `VOICE_API_URL` | HTTPS endpoint that generates one narration audio clip |
| `MUSIC_API_URL` | HTTPS endpoint that generates instrumental music |

Add the corresponding API keys as Actions secrets when required:
`TEXT_API_KEY`, `VIDEO_API_KEY`, `VOICE_API_KEY`, and `MUSIC_API_KEY`.
Keys are sent as bearer tokens and are never stored in source or printed by the
pipeline. Endpoints can be configured without a key if the service does not require
authentication. `API_TIMEOUT_SECONDS` defaults to 300 and can be set as a repository
Actions variable.

### Endpoint contract

Each endpoint must accept an HTTPS `POST` with a JSON body and return a JSON object
synchronously. Asset URLs in responses must be HTTPS and remain accessible to the
runner. Provider APIs that use different authentication headers, asynchronous job
polling, or different response formats need a small provider-specific adapter that
implements the same contract; provider URLs alone cannot make incompatible APIs
interchangeable.

* **Text** receives `task`, `topic`, `audience`, `target_duration_seconds`,
  `aspect_ratio`, `instructions`, and `response_schema`. Return
  `{"title":"...", "hook":"...", "scenes":[{"narration":"...", "visual_prompt":"...", "caption":"...", "duration_seconds":8}]}`.
  Return 1–12 scenes, with scene durations between 2 and 45 seconds. The planner
  asks for a unique concept and strong hook; it does not claim live trend research unless the
  configured text service supplies trustworthy trend evidence.
* **Video** receives `prompt`, `duration_seconds`, `aspect_ratio` (`9:16`),
  `resolution` (`1080x1920`), `format` (`mp4`), and `scene_number`. Return
  `{"video_url":"https://..."}` pointing to a real video with a video stream.
* **Voice** receives `text`, `format` (`mp3`), `scene_number`, and `style`. Return
  `{"audio_url":"https://..."}` pointing to real narration audio.
* **Music** receives `prompt`, `duration_seconds`, `format` (`mp3`), and
  `instrumental`. Return `{"audio_url":"https://..."}` pointing to real music.

The video endpoint should return a clip at least as long as the generated voiceover
for that scene. The pipeline verifies generated streams and refuses to render if a
scene is too short, a provider response is invalid, or FFmpeg fails. It trims/crops
scenes to vertical, applies fade transitions and captions, mixes narration with
background music, and validates the final dimensions and audio stream.

## Run

1. Configure the four endpoint variables and any required secrets above.
2. Open **Actions → Generate AI video → Run workflow**.
3. Enter a topic, audience, and target duration (30–180 seconds).
4. Download `generated-video-<run-id>-<attempt>` from the completed run's artifacts.

No schedule is configured; each generation starts only when manually dispatched.
Each run may incur charges from the configured providers and GitHub Actions.

## Run locally

Install Python 3.12+ and FFmpeg with `ffprobe` and the FFmpeg subtitles/libass
filter available. Export the same endpoint and key environment variables, then run:

```sh
python -m unittest discover -s tests -v
python -m ai_video_generator.cli \
  --topic "A topic to explore" \
  --audience "General audience" \
  --duration-seconds 45 \
  --output-dir artifacts/local-run
```

The output directory contains the plan, generated scene and audio source files,
captions, and `final-video.mp4`. A successful run prints the verified final file
path; a failed run exits non-zero and never reports a successful render.
