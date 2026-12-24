from __future__ import annotations

import pytest

from neuralink_bot.engine import DilemmaEngine, PathEntry, Session, StaleAction


class SequenceRng:
    """Replays predetermined outcome indices."""

    def __init__(self, values: list[int]) -> None:
        self.values = list(values)

    def __call__(self, size: int) -> int:
        assert self.values, "the engine drew more outcomes than expected"
        return self.values.pop(0) % size


def collect_terminal_paths(scenario):
    def walk(node_id: str, actions: tuple):
        node = scenario.node(node_id)
        if node.is_ending:
            return [(actions, node.id)]
        paths = []
        if node.type == "decision":
            for choice in node.choices:
                paths += walk(choice.next_id, actions + (("choice", node.id, choice.id),))
        else:
            for index, outcome in enumerate(node.outcomes):
                paths += walk(
                    outcome.next_id,
                    actions + (("outcome", node.id, index),),
                )
        return paths

    return walk(scenario.entry_node, ())


def replay(scenario, actions) -> tuple[Session, object]:
    outcome_indices = [action[2] for action in actions if action[0] == "outcome"]
    engine = DilemmaEngine(scenario, rng=SequenceRng(outcome_indices))
    session = engine.start(chat_id=1, user_id=2)
    step = None
    for kind, node_id, value in actions:
        if kind == "choice":
            step = engine.choose(session, node_id, value)
        else:
            step = engine.resolve_outcome(session, node_id)
    return session, step


def test_start_session(scenario) -> None:
    engine = DilemmaEngine(scenario)
    session = engine.start(chat_id=10, user_id=20)
    assert session.node_id == scenario.entry_node
    assert session.path == []
    assert not session.finished
    assert engine.current_node(session).type == "decision"


def test_all_terminal_paths_are_playable(scenario) -> None:
    paths = collect_terminal_paths(scenario)
    assert paths
    reached = set()
    for actions, expected_ending in paths:
        session, step = replay(scenario, actions)
        assert step is not None
        assert step.node.id == expected_ending
        assert session.finished
        reached.add(expected_ending)

    assert reached == {ending.id for ending in scenario.ending_nodes()}
    assert len(paths) == 8


def test_outcome_fork_is_selected_not_chosen(scenario) -> None:
    engine = DilemmaEngine(scenario, forced_outcome=0)
    session = engine.start(1, 1)

    step = engine.choose(session, "start", "deploy_now")
    assert step.node.id == "consent_and_review"

    step = engine.choose(session, "consent_and_review", "skip_review")
    assert step.node.type == "outcome"
    assert step.node.id == "early_deployment"
    assert step.resolved_outcome is None
    assert session.outcome_next == "deployment_success"
    assert not session.finished

    step = engine.resolve_outcome(session, "early_deployment")
    assert step.node.id == "deployment_success"
    assert step.resolved_outcome is not None
    assert step.resolved_outcome.condition.startswith("The decoder interprets")
    assert session.outcome_next is None


def test_success_branch_reaches_defend_ending(scenario) -> None:
    engine = DilemmaEngine(scenario, forced_outcome=0)
    session = engine.start(1, 1)
    engine.choose(session, "start", "deploy_now")
    engine.choose(session, "consent_and_review", "skip_review")
    engine.resolve_outcome(session, "early_deployment")
    step = engine.choose(session, "deployment_success", "defend_release")

    assert step.node.id == "ending_01_defend_release"
    assert session.finished
    assert [entry.choice_id for entry in session.path] == [
        "deploy_now",
        "skip_review",
        "defend_release",
    ]


def test_failure_branch_reaches_responsibility_ending(scenario) -> None:
    engine = DilemmaEngine(scenario, forced_outcome=1)
    session = engine.start(1, 1)
    engine.choose(session, "start", "deploy_now")
    engine.choose(session, "consent_and_review", "skip_review")
    engine.resolve_outcome(session, "early_deployment")
    step = engine.choose(session, "decoder_failure", "take_responsibility")

    assert step.node.id == "ending_03_take_responsibility"
    assert session.finished


def test_random_outcome_uses_rng(scenario) -> None:
    engine = DilemmaEngine(scenario, rng=lambda size: size - 1)
    session = engine.start(1, 1)
    engine.choose(session, "start", "deploy_now")
    engine.choose(session, "consent_and_review", "skip_review")
    assert session.outcome_next == "decoder_failure"


def test_forced_outcome_wraps_around(scenario) -> None:
    engine = DilemmaEngine(scenario, forced_outcome=2)
    session = engine.start(1, 1)
    engine.choose(session, "start", "deploy_now")
    engine.choose(session, "consent_and_review", "skip_review")
    assert session.outcome_next == "deployment_success"


def test_stale_choice_from_earlier_step(scenario) -> None:
    engine = DilemmaEngine(scenario, forced_outcome=0)
    session = engine.start(1, 1)
    engine.choose(session, "start", "pause_report")

    with pytest.raises(StaleAction):
        engine.choose(session, "start", "deploy_now")


def test_unknown_choice_is_rejected(scenario) -> None:
    engine = DilemmaEngine(scenario, forced_outcome=0)
    session = engine.start(1, 1)
    with pytest.raises(StaleAction):
        engine.choose(session, "start", "does_not_exist")


def test_choice_on_outcome_node_is_rejected(scenario) -> None:
    engine = DilemmaEngine(scenario, forced_outcome=0)
    session = engine.start(1, 1)
    engine.choose(session, "start", "deploy_now")
    engine.choose(session, "consent_and_review", "skip_review")

    with pytest.raises(StaleAction):
        engine.choose(session, "early_deployment", "skip_review")


def test_outcome_cannot_be_resolved_twice(scenario) -> None:
    engine = DilemmaEngine(scenario, forced_outcome=0)
    session = engine.start(1, 1)
    engine.choose(session, "start", "deploy_now")
    engine.choose(session, "consent_and_review", "skip_review")
    engine.resolve_outcome(session, "early_deployment")

    with pytest.raises(StaleAction):
        engine.resolve_outcome(session, "early_deployment")


def test_outcome_resolution_requires_outcome_node(scenario) -> None:
    engine = DilemmaEngine(scenario, forced_outcome=0)
    session = engine.start(1, 1)
    with pytest.raises(StaleAction):
        engine.resolve_outcome(session, "start")


def test_finished_session_rejects_more_actions(scenario) -> None:
    engine = DilemmaEngine(scenario, forced_outcome=0)
    session = engine.start(1, 1)
    engine.choose(session, "start", "pause_report")
    engine.choose(session, "pause_report_path", "keep_update_blocked")
    assert session.finished

    with pytest.raises(StaleAction):
        engine.choose(session, "pause_report_path", "supervised_test")


def test_session_roundtrip(scenario) -> None:
    engine = DilemmaEngine(scenario, forced_outcome=0)
    session = engine.start(1, 1)
    engine.choose(session, "start", "deploy_now")
    engine.choose(session, "consent_and_review", "skip_review")

    restored = Session.from_dict(session.to_dict())
    assert restored == session
    assert restored.node_id == "early_deployment"
    assert restored.outcome_next == "deployment_success"
    assert restored.path[-1] == PathEntry("consent_and_review", "skip_review")
