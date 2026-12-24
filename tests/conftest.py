from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from neuralink_bot.scenario import Scenario, load_scenario  # noqa: E402

SCENARIO_PATH = ROOT / "scenario.json"


@pytest.fixture(scope="session")
def scenario() -> Scenario:
    return load_scenario(SCENARIO_PATH)


@pytest.fixture(scope="session")
def scenario_data() -> dict:
    return json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
