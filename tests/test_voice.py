from __future__ import annotations

from neuralink_bot.voice import narration_text


def test_start_narration_has_title_and_prompt(scenario) -> None:
    node = scenario.node("start")
    text = narration_text(node, scenario)

    assert scenario.title in text
    assert "Please don't take this chance away" in text
    assert text.endswith("What will you do?")


def test_decision_narration_has_prompt(scenario) -> None:
    node = scenario.node("consent_and_review")
    text = narration_text(node, scenario)

    assert " ".join(node.text.split()) in text
    assert text.endswith("What will you do?")
    assert scenario.title not in text


def test_outcome_narration_is_scene_only(scenario) -> None:
    node = scenario.node("early_deployment")
    text = narration_text(node, scenario)

    assert text == " ".join(node.text.split())
    assert "What will you do?" not in text


def test_ending_narration_omits_acm_analysis(scenario) -> None:
    node = scenario.node("ending_01_defend_release")
    text = narration_text(node, scenario)

    assert node.title in text
    assert " ".join(node.text.split()) in text
    for evaluation in node.evaluations:
        assert evaluation.application not in text
