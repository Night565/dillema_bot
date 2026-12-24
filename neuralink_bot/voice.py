"""Narration text building and offline voice generation.

The bot itself never calls a text-to-speech service: narration is generated ahead
of time into ``assets/voice/`` and referenced from the scenario. The generator is
here so the voice can be rebuilt or replaced later.
"""

from __future__ import annotations

import asyncio
import copy
import json
from pathlib import Path

from .scenario import Node, Scenario, parse_scenario

DEFAULT_VOICE = "en-US-AndrewNeural"
DEFAULT_RATE = "-5%"
VOICE_DIRNAME = Path("assets") / "voice"


def narration_text(node: Node, scenario: Scenario) -> str:
    """Return the text that should be spoken for a node.

    Only the story is narrated. The ACM analysis at endings stays silent, so
    the audio remains a scene, not a lecture.
    """
    text = " ".join(node.text.split())

    if node.is_ending:
        title = " ".join((node.title or "").split())
        return f"{title}. {text}" if title else text

    if node.type == "decision":
        prefix = f"{scenario.title}. " if node.id == scenario.entry_node else ""
        return f"{prefix}{text} What will you do?"

    return text


async def synthesize_edge(
    text: str,
    out_path: str | Path,
    *,
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    pitch: str = "+0Hz",
    attempts: int = 3,
) -> Path:
    """Synthesize speech with Microsoft Edge neural voices (no API key)."""
    import edge_tts

    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None

    for attempt in range(1, attempts + 1):
        target.unlink(missing_ok=True)
        try:
            communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
            await asyncio.wait_for(communicate.save(str(target)), timeout=45)
            if not target.is_file() or target.stat().st_size == 0:
                raise RuntimeError("TTS returned an empty audio file")
            return target
        except Exception as exc:  # network and service errors vary
            last_error = exc
            target.unlink(missing_ok=True)
            if attempt < attempts:
                await asyncio.sleep(2 * attempt)

    raise RuntimeError(f"Voice generation failed for {target.name}: {last_error}")


async def generate_voice_files(
    scenario_path: str | Path,
    *,
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    force: bool = False,
    only: set[str] | None = None,
) -> dict[str, Path]:
    """Generate narration for scenario nodes and record it in scenario.json."""
    scenario_path = Path(scenario_path).resolve()
    raw = json.loads(scenario_path.read_text(encoding="utf-8"))

    # Existing voice paths may be stale while regenerating, so validate a copy
    # with them removed.
    check = copy.deepcopy(raw)
    for item in check.get("nodes", {}).values():
        if isinstance(item, dict):
            item.pop("voice", None)
    scenario = parse_scenario(check, base_dir=scenario_path.parent)

    if only:
        unknown = only - set(scenario.nodes)
        if unknown:
            raise ValueError(f"Unknown node ids: {', '.join(sorted(unknown))}")

    voice_dir = scenario_path.parent / VOICE_DIRNAME
    generated: dict[str, Path] = {}

    for node in scenario.nodes.values():
        if only and node.id not in only:
            continue
        target = voice_dir / f"{node.id}.mp3"
        if target.is_file() and target.stat().st_size > 0 and not force:
            generated[node.id] = target
            continue
        await synthesize_edge(narration_text(node, scenario), target, voice=voice, rate=rate)
        generated[node.id] = target

    for node_id, path in generated.items():
        raw["nodes"][node_id]["voice"] = path.relative_to(scenario_path.parent).as_posix()

    scenario_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return generated
