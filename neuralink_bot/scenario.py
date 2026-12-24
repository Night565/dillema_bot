"""Loading and validation of the dilemma scenario.

The scenario is a data file (``scenario.json``) that describes the story graph
and the ACM ethical analysis shown at the endings. Keeping it separate from the
bot code means the story can be edited without touching Python.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

NODE_TYPES = frozenset({"decision", "outcome", "ending"})

DEFAULT_ASSESSMENT_VALUES = frozenset(
    {
        "violated",
        "respected",
        "respected_in_response_to_incident",
        "respected_in_follow_up",
        "respected_in_remediation",
        "partially_respected_pending_fixes",
        "respected_with_continuous_reassessment",
        "respected_if_safeguards_are_effective",
        "respected_if_controls_work",
    }
)


class ScenarioError(ValueError):
    """Raised when the scenario file is missing, malformed, or inconsistent."""


@dataclass(frozen=True, slots=True)
class Choice:
    id: str
    text: str
    next_id: str


@dataclass(frozen=True, slots=True)
class OutcomeBranch:
    condition: str
    next_id: str


@dataclass(frozen=True, slots=True)
class Evaluation:
    principle_id: str
    assessment: str
    application: str


@dataclass(frozen=True, slots=True)
class Node:
    id: str
    type: str
    text: str
    choices: tuple[Choice, ...] = ()
    title: str | None = None
    outcomes: tuple[OutcomeBranch, ...] = ()
    evaluations: tuple[Evaluation, ...] = ()
    figma_node_id: str | None = None
    image: Path | None = None
    voice: Path | None = None

    @property
    def is_ending(self) -> bool:
        return self.type == "ending"


@dataclass(frozen=True, slots=True)
class Principle:
    id: str
    official_title: str
    section: str
    meaning: str
    application_to_story: str


@dataclass(frozen=True, slots=True)
class Scenario:
    schema_version: str
    scenario_id: str
    title: str
    language: str
    fiction_notice: str
    entry_node: str
    nodes: Mapping[str, Node]
    principles: Mapping[str, Principle]
    sources: tuple[str, ...]
    assessment_values: frozenset[str]

    def node(self, node_id: str) -> Node:
        try:
            return self.nodes[node_id]
        except KeyError:
            raise ScenarioError(f"Unknown node id: {node_id!r}") from None

    def principle(self, principle_id: str) -> Principle:
        try:
            return self.principles[principle_id]
        except KeyError:
            raise ScenarioError(f"Unknown principle id: {principle_id!r}") from None

    def ending_nodes(self) -> tuple[Node, ...]:
        return tuple(n for n in self.nodes.values() if n.is_ending)

    def decisions(self) -> tuple[Node, ...]:
        return tuple(n for n in self.nodes.values() if n.type == "decision")


def load_scenario(path: str | Path) -> Scenario:
    """Read and validate a scenario file."""
    scenario_path = Path(path)
    try:
        raw_text = scenario_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ScenarioError(f"Scenario file not found: {scenario_path}") from None
    except OSError as exc:
        raise ScenarioError(f"Cannot read scenario file {scenario_path}: {exc}") from exc

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ScenarioError(f"Scenario file is not valid JSON: {exc}") from exc

    return parse_scenario(data, base_dir=scenario_path.parent)


def parse_scenario(data: Any, *, base_dir: Path | None = None) -> Scenario:
    """Validate a decoded scenario document and build typed objects.

    ``base_dir`` is the directory relative image paths in the scenario are
    resolved against. It defaults to the project root.
    """
    if not isinstance(data, dict):
        raise ScenarioError("Scenario root must be a JSON object.")

    schema_version = _require_str(data, "schema_version", "root")
    scenario_id = _require_str(data, "scenario_id", "root")
    title = _require_str(data, "title", "root")
    language = _require_str(data, "language", "root")
    fiction_notice = _require_str(data, "fiction_notice", "root")
    entry_node = _require_str(data, "entry_node", "root")

    raw_principles = data.get("acm_principles")
    if not isinstance(raw_principles, dict) or not raw_principles:
        raise ScenarioError("'acm_principles' must be a non-empty object.")
    principles = _parse_principles(raw_principles)

    raw_notes = data.get("implementation_notes") or {}
    raw_values = raw_notes.get("assessment_values") if isinstance(raw_notes, dict) else None
    if raw_values is None:
        assessment_values = DEFAULT_ASSESSMENT_VALUES
    else:
        if not isinstance(raw_values, list) or not all(isinstance(v, str) for v in raw_values):
            raise ScenarioError(
                "'implementation_notes.assessment_values' must be a list of strings."
            )
        assessment_values = frozenset(raw_values)

    raw_nodes = data.get("nodes")
    if not isinstance(raw_nodes, dict) or not raw_nodes:
        raise ScenarioError("'nodes' must be a non-empty object.")
    image_base = (base_dir or Path(__file__).resolve().parent.parent).resolve()
    nodes = _parse_nodes(raw_nodes, principles, assessment_values, image_base)

    if entry_node not in nodes:
        raise ScenarioError(f"Entry node {entry_node!r} is not defined in 'nodes'.")
    if nodes[entry_node].type != "decision":
        raise ScenarioError(f"Entry node {entry_node!r} must be a decision node.")

    _validate_transitions(nodes)

    raw_sources = data.get("sources") or []
    if not isinstance(raw_sources, list) or not all(isinstance(s, str) for s in raw_sources):
        raise ScenarioError("'sources' must be a list of strings.")

    return Scenario(
        schema_version=schema_version,
        scenario_id=scenario_id,
        title=title,
        language=language,
        fiction_notice=fiction_notice,
        entry_node=entry_node,
        nodes=MappingProxyType(nodes),
        principles=MappingProxyType(principles),
        sources=tuple(raw_sources),
        assessment_values=assessment_values,
    )


def _parse_principles(raw: Mapping[str, Any]) -> dict[str, Principle]:
    principles: dict[str, Principle] = {}
    for principle_id, item in raw.items():
        if not isinstance(principle_id, str) or not principle_id.strip():
            raise ScenarioError("Principle ids must be non-empty strings.")
        if not isinstance(item, dict):
            raise ScenarioError(f"Principle {principle_id!r} must be an object.")
        principles[principle_id] = Principle(
            id=principle_id,
            official_title=_require_str(item, "official_title", f"principle {principle_id!r}"),
            section=_require_str(item, "section", f"principle {principle_id!r}"),
            meaning=_require_str(item, "meaning", f"principle {principle_id!r}"),
            application_to_story=_require_str(
                item, "application_to_story", f"principle {principle_id!r}"
            ),
        )
    return principles


def _parse_nodes(
    raw: Mapping[str, Any],
    principles: Mapping[str, Principle],
    assessment_values: frozenset[str],
    base_dir: Path,
) -> dict[str, Node]:
    nodes: dict[str, Node] = {}
    for node_id, item in raw.items():
        if not isinstance(node_id, str) or not node_id.strip():
            raise ScenarioError("Node ids must be non-empty strings.")
        if not isinstance(item, dict):
            raise ScenarioError(f"Node {node_id!r} must be an object.")

        node_type = _require_str(item, "type", f"node {node_id!r}")
        if node_type not in NODE_TYPES:
            raise ScenarioError(
                f"Node {node_id!r} has unsupported type {node_type!r}; "
                f"expected one of {sorted(NODE_TYPES)}."
            )

        node = Node(
            id=node_id,
            type=node_type,
            text=_require_str(item, "text", f"node {node_id!r}"),
            figma_node_id=(
                item.get("figma_node_id") if isinstance(item.get("figma_node_id"), str) else None
            ),
            image=_parse_media_path(item, node_id, "image", base_dir),
            voice=_parse_media_path(item, node_id, "voice", base_dir),
        )

        if node_type == "decision":
            node = _with_choices(node, item)
        elif node_type == "outcome":
            node = _with_outcomes(node, item)
        else:
            node = _with_evaluations(node, item, principles, assessment_values)

        nodes[node_id] = node
    return nodes


def _with_choices(node: Node, item: Mapping[str, Any]) -> Node:
    if "outcomes" in item:
        raise ScenarioError(f"Decision node {node.id!r} must not define outcomes.")
    raw_choices = item.get("choices")
    if not isinstance(raw_choices, list) or not raw_choices:
        raise ScenarioError(f"Decision node {node.id!r} must define a non-empty 'choices' list.")

    choices: list[Choice] = []
    seen: set[str] = set()
    for index, choice in enumerate(raw_choices):
        where = f"node {node.id!r} choice #{index + 1}"
        if not isinstance(choice, dict):
            raise ScenarioError(f"{where} must be an object.")
        choice_id = _require_str(choice, "id", where)
        if choice_id in seen:
            raise ScenarioError(f"Duplicate choice id {choice_id!r} in node {node.id!r}.")
        seen.add(choice_id)
        choices.append(
            Choice(
                id=choice_id,
                text=_require_str(choice, "text", where),
                next_id=_require_str(choice, "next", where),
            )
        )
    return Node(
        id=node.id,
        type=node.type,
        text=node.text,
        choices=tuple(choices),
        figma_node_id=node.figma_node_id,
        image=node.image,
        voice=node.voice,
    )


def _with_outcomes(node: Node, item: Mapping[str, Any]) -> Node:
    if "choices" in item:
        raise ScenarioError(f"Outcome node {node.id!r} must not define choices.")
    raw_outcomes = item.get("outcomes")
    if not isinstance(raw_outcomes, list) or not raw_outcomes:
        raise ScenarioError(f"Outcome node {node.id!r} must define a non-empty 'outcomes' list.")

    outcomes: list[OutcomeBranch] = []
    for index, outcome in enumerate(raw_outcomes):
        where = f"node {node.id!r} outcome #{index + 1}"
        if not isinstance(outcome, dict):
            raise ScenarioError(f"{where} must be an object.")
        outcomes.append(
            OutcomeBranch(
                condition=_require_str(outcome, "condition", where),
                next_id=_require_str(outcome, "next", where),
            )
        )
    return Node(
        id=node.id,
        type=node.type,
        text=node.text,
        outcomes=tuple(outcomes),
        figma_node_id=node.figma_node_id,
        image=node.image,
        voice=node.voice,
    )


def _with_evaluations(
    node: Node,
    item: Mapping[str, Any],
    principles: Mapping[str, Principle],
    assessment_values: frozenset[str],
) -> Node:
    if "choices" in item or "outcomes" in item:
        raise ScenarioError(f"Ending {node.id!r} must not have transitions.")
    title = _require_str(item, "title", f"ending {node.id!r}")
    raw_evaluations = item.get("ethical_evaluation")
    if not isinstance(raw_evaluations, list) or not raw_evaluations:
        raise ScenarioError(
            f"Ending {node.id!r} must define a non-empty 'ethical_evaluation' list."
        )

    evaluations: list[Evaluation] = []
    for index, evaluation in enumerate(raw_evaluations):
        where = f"ending {node.id!r} evaluation #{index + 1}"
        if not isinstance(evaluation, dict):
            raise ScenarioError(f"{where} must be an object.")
        principle_id = _require_str(evaluation, "principle_id", where)
        if principle_id not in principles:
            raise ScenarioError(f"{where} references unknown principle {principle_id!r}.")
        assessment = _require_str(evaluation, "assessment", where)
        if assessment not in assessment_values:
            raise ScenarioError(f"{where} uses unsupported assessment {assessment!r}.")
        evaluations.append(
            Evaluation(
                principle_id=principle_id,
                assessment=assessment,
                application=_require_str(evaluation, "application", where),
            )
        )

    return Node(
        id=node.id,
        type=node.type,
        text=node.text,
        title=title,
        evaluations=tuple(evaluations),
        figma_node_id=node.figma_node_id,
        image=node.image,
        voice=node.voice,
    )


def _validate_transitions(nodes: Mapping[str, Node]) -> None:
    for node in nodes.values():
        for choice in node.choices:
            _validate_next(nodes, node.id, f"choice {choice.id!r}", choice.next_id)
        for index, outcome in enumerate(node.outcomes, start=1):
            _validate_next(nodes, node.id, f"outcome #{index}", outcome.next_id)
        if node.type == "ending" and (node.choices or node.outcomes):
            raise ScenarioError(f"Ending node {node.id!r} must not have transitions.")


def _validate_next(nodes: Mapping[str, Node], node_id: str, origin: str, next_id: str) -> None:
    if next_id not in nodes:
        raise ScenarioError(f"Node {node_id!r} ({origin}) points to unknown node {next_id!r}.")


def _parse_media_path(
    item: Mapping[str, Any], node_id: str, field: str, base_dir: Path
) -> Path | None:
    raw = item.get(field)
    if raw is None:
        return None
    if not isinstance(raw, str) or not raw.strip():
        raise ScenarioError(f"Node {node_id!r} has an empty or invalid '{field}' field.")
    path = (base_dir / raw).expanduser().resolve()
    if not path.is_file():
        raise ScenarioError(
            f"Node {node_id!r} references a missing {field} file {raw!r} (resolved to {path})."
        )
    return path


def _require_str(data: Mapping[str, Any], key: str, where: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ScenarioError(f"Missing or empty string field {key!r} in {where}.")
    return value
