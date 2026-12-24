from __future__ import annotations

import copy
from pathlib import Path

import pytest

from neuralink_bot import keyboards, render
from neuralink_bot.scenario import ScenarioError, parse_scenario

ROOT = Path(__file__).resolve().parents[1]


def _flatten(markup) -> list:
    return [button for row in markup.inline_keyboard for button in row]


def test_metadata(scenario) -> None:
    assert scenario.schema_version == "1.0"
    assert scenario.scenario_id == "neuralink_bci_software_release_ethics"
    assert scenario.entry_node == "start"
    assert len(scenario.ending_nodes()) == 8
    assert len(scenario.principles) == 9
    assert "fictional" in scenario.fiction_notice.lower()


def test_all_nodes_are_reachable(scenario) -> None:
    reachable: set[str] = set()
    stack = [scenario.entry_node]
    while stack:
        node_id = stack.pop()
        if node_id in reachable:
            continue
        reachable.add(node_id)
        node = scenario.node(node_id)
        stack.extend(choice.next_id for choice in node.choices)
        stack.extend(outcome.next_id for outcome in node.outcomes)

    assert reachable == set(scenario.nodes), "unreachable nodes in scenario"


def test_endings_have_analysis(scenario) -> None:
    for ending in scenario.ending_nodes():
        assert ending.title
        assert ending.evaluations
        for evaluation in ending.evaluations:
            principle = scenario.principle(evaluation.principle_id)
            assert principle.meaning
            assert evaluation.application
            assert evaluation.assessment in scenario.assessment_values


def test_every_node_has_an_image(scenario) -> None:
    for node in scenario.nodes.values():
        assert node.image is not None, node.id
        assert node.image.is_file(), node.id
        assert node.image.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}


def test_every_node_has_a_voice(scenario) -> None:
    for node in scenario.nodes.values():
        assert node.voice is not None, node.id
        assert node.voice.is_file(), node.id
        assert node.voice.suffix.lower() == ".mp3"
        assert node.voice.stat().st_size > 0


def test_choice_ids_are_unique_per_node(scenario) -> None:
    for node in scenario.decisions():
        ids = [choice.id for choice in node.choices]
        assert len(ids) == len(set(ids)), node.id
        assert len(ids) >= 2, node.id


def test_callback_data_fits_telegram_limit(scenario) -> None:
    markups = [
        *(keyboards.choices(node) for node in scenario.decisions()),
        keyboards.start_choices(scenario.node("start")),
        *(keyboards.ending(scenario, node) for node in scenario.ending_nodes()),
        keyboards.about(),
        keyboards.principles_list(scenario),
        keyboards.principle_detail("1.2"),
    ]
    for markup in markups:
        for button in _flatten(markup):
            assert button.callback_data
            assert len(button.callback_data.encode("utf-8")) <= 64, button.callback_data


def test_every_choice_renders(scenario) -> None:
    for node in scenario.decisions():
        rendered = render.render_node(node)
        chunks = rendered.chunks()
        assert chunks
        assert all(len(text) <= render.SAFE_LIMIT for text, _ in chunks)
        assert rendered.keyboard is not None
        assert [button.text for button in _flatten(rendered.keyboard)] == [
            choice.text for choice in node.choices
        ]


def test_start_rendering(scenario) -> None:
    node = scenario.node("start")
    rendered = render.render_start(scenario, node)
    text = "\n".join(chunk for chunk, _ in rendered.chunks())
    assert scenario.title in text
    assert scenario.fiction_notice in text
    assert "ACM Code of Ethics" in text
    for principle in scenario.principles.values():
        assert principle.id in text
        assert principle.official_title.rstrip(".") in text
    assert text.index("ACM Code of Ethics") < text.index("Decision")
    assert node.text in text
    assert rendered.keyboard is not None
    buttons = _flatten(rendered.keyboard)
    assert [button.text for button in buttons[: len(node.choices)]] == [
        choice.text for choice in node.choices
    ]
    assert len(buttons) == len(node.choices) + 1
    assert buttons[-1].callback_data == "principles"


def test_rejects_dangling_transition(scenario_data) -> None:
    broken = copy.deepcopy(scenario_data)
    broken["nodes"]["start"]["choices"][0]["next"] = "missing_node"
    with pytest.raises(ScenarioError, match="unknown node"):
        parse_scenario(broken, base_dir=ROOT)


def test_rejects_missing_scene_image(scenario_data) -> None:
    broken = copy.deepcopy(scenario_data)
    broken["nodes"]["start"]["image"] = "assets/scenes/missing.jpg"
    with pytest.raises(ScenarioError, match="missing image"):
        parse_scenario(broken, base_dir=ROOT)


def test_rejects_missing_scene_voice(scenario_data) -> None:
    broken = copy.deepcopy(scenario_data)
    broken["nodes"]["start"]["voice"] = "assets/voice/missing.mp3"
    with pytest.raises(ScenarioError, match="missing voice"):
        parse_scenario(broken, base_dir=ROOT)


def test_rejects_unknown_principle(scenario_data) -> None:
    broken = copy.deepcopy(scenario_data)
    broken["nodes"]["ending_01_defend_release"]["ethical_evaluation"][0]["principle_id"] = "9.9"
    with pytest.raises(ScenarioError, match="unknown principle"):
        parse_scenario(broken, base_dir=ROOT)


def test_rejects_unsupported_assessment(scenario_data) -> None:
    broken = copy.deepcopy(scenario_data)
    broken["nodes"]["ending_01_defend_release"]["ethical_evaluation"][0]["assessment"] = "bad"
    with pytest.raises(ScenarioError, match="unsupported assessment"):
        parse_scenario(broken, base_dir=ROOT)


def test_rejects_unknown_node_type(scenario_data) -> None:
    broken = copy.deepcopy(scenario_data)
    broken["nodes"]["start"]["type"] = "quiz"
    with pytest.raises(ScenarioError, match="unsupported type"):
        parse_scenario(broken, base_dir=ROOT)


def test_rejects_ending_with_choices(scenario_data) -> None:
    broken = copy.deepcopy(scenario_data)
    broken["nodes"]["ending_01_defend_release"]["choices"] = [
        {"id": "x", "text": "x", "next": "start"}
    ]
    with pytest.raises(ScenarioError, match="must not have transitions"):
        parse_scenario(broken, base_dir=ROOT)


def test_rejects_missing_entry(scenario_data) -> None:
    broken = copy.deepcopy(scenario_data)
    broken["entry_node"] = "nowhere"
    with pytest.raises(ScenarioError, match="Entry node"):
        parse_scenario(broken, base_dir=ROOT)
