import argparse
import sys
from pathlib import Path

from ai_video_generator.pipeline import run_pipeline


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate and render an AI video.")
    parser.add_argument("--topic", required=True)
    parser.add_argument("--audience", default="General audience")
    parser.add_argument("--duration-seconds", required=True, type=int)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    try:
        output = run_pipeline(
            args.topic, args.audience, args.duration_seconds, args.output_dir
        )
    except (ValueError, RuntimeError) as error:
        print(f"Video generation failed: {error}", file=sys.stderr)
        return 1

    print(f"Video generated and verified: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
