#!/usr/bin/env python3
"""Generate the bot's scene narration with Microsoft Edge neural voices."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from neuralink_bot.voice import DEFAULT_RATE, DEFAULT_VOICE, generate_voice_files  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", type=Path, default=ROOT / "scenario.json")
    parser.add_argument("--voice", default=DEFAULT_VOICE)
    parser.add_argument("--rate", default=DEFAULT_RATE, help="e.g. -5%% or +0%%")
    parser.add_argument("--only", nargs="+", metavar="NODE_ID")
    parser.add_argument("--force", action="store_true", help="regenerate existing files")
    parser.add_argument(
        "--list-voices",
        action="store_true",
        help="list English Edge voices and exit",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.list_voices:
        import edge_tts

        voices = asyncio.run(edge_tts.list_voices())
        for item in voices:
            if item["ShortName"].startswith("en-"):
                gender = item.get("Gender", "")
                friendly = item.get("FriendlyName", "")
                print(f"{item['ShortName']:32} {gender:8} {friendly}")
        return 0

    try:
        generated = asyncio.run(
            generate_voice_files(
                args.scenario,
                voice=args.voice,
                rate=args.rate,
                force=args.force,
                only=set(args.only) if args.only else None,
            )
        )
    except Exception as exc:
        print(f"Voice generation failed: {exc}", file=sys.stderr)
        return 1

    total = sum(path.stat().st_size for path in generated.values())
    print(f"Generated {len(generated)} scene(s), {total / 1024 / 1024:.1f} MiB total.")
    for node_id, path in sorted(generated.items()):
        print(f"  {node_id:34} {path.name} ({path.stat().st_size / 1024:.0f} KiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
