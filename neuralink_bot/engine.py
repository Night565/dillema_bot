"""The state machine that walks a player through the scenario graph."""

from __future__ import annotations

import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .scenario import Node, OutcomeBranch, Scenario, ScenarioError


class StaleAction(Exception):
    """Raised when a callback no longer matches the player's current position."""


@dataclass(frozen=True, slots=True)
class PathEntry:
    """One choice the player made, kept for the end-of-run recap."""

    node_id: str
    choice_id: str


@dataclass(slots=True)
class Session:
    """A single player's progress through the scenario."""

    chat_id: int
    user_id: int
    node_id: str
    path: list[PathEntry] = field(default_factory=list)
    outcome_next: str | None = None
    outcome_condition: str | None = None
    finished: bool = False
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return {
            "chat_id": self.chat_id,
            "user_id": self.user_id,
            "node_id": self.node_id,
            "path": [
                {"node_id": entry.node_id, "choice_id": entry.choice_id} for entry in self.path
            ],
            "outcome_next": self.outcome_next,
            "outcome_condition": self.outcome_condition,
            "finished": self.finished,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Session:
        path = [
            PathEntry(node_id=str(item["node_id"]), choice_id=str(item["choice_id"]))
            for item in data.get("path", [])
            if isinstance(item, dict)
        ]
        return cls(
            chat_id=int(data["chat_id"]),
            user_id=int(data["user_id"]),
            node_id=str(data["node_id"]),
            path=path,
            outcome_next=data.get("outcome_next"),
            outcome_condition=data.get("outcome_condition"),
            finished=bool(data.get("finished", False)),
            updated_at=float(data.get("updated_at", 0.0)),
        )


@dataclass(frozen=True, slots=True)
class Step:
    """Result of a transition: where the player is and what just happened."""

    node: Node
    resolved_outcome: OutcomeBranch | None = None


class DilemmaEngine:
    """Applies scenario rules to sessions.

    ``forced_outcome`` (0-based index into a fork's outcomes) makes the
    otherwise random branch deterministic, which is useful for demos and tests.
    """

    def __init__(
        self,
        scenario: Scenario,
        *,
        forced_outcome: int | None = None,
        rng: Callable[[int], int] | None = None,
    ) -> None:
        self._scenario = scenario
        self._forced_outcome = forced_outcome
        self._rng = rng or secrets.randbelow

    @property
    def scenario(self) -> Scenario:
        return self._scenario

    def start(self, chat_id: int, user_id: int) -> Session:
        entry = self._scenario.node(self._scenario.entry_node)
        return Session(
            chat_id=chat_id,
            user_id=user_id,
            node_id=entry.id,
            finished=entry.is_ending,
        )

    def current_node(self, session: Session) -> Node:
        try:
            return self._scenario.node(session.node_id)
        except ScenarioError:
            raise StaleAction(f"Session points at unknown node {session.node_id!r}.") from None

    def choose(self, session: Session, node_id: str, choice_id: str) -> Step:
        """Apply a player's choice and move to the next node."""
        if session.finished:
            raise StaleAction("This run is already finished.")

        node = self.current_node(session)
        if node.id != node_id:
            raise StaleAction("This choice belongs to an earlier step.")
        if node.type != "decision":
            raise StaleAction("The current node is not a decision.")

        choice = next((item for item in node.choices if item.id == choice_id), None)
        if choice is None:
            raise StaleAction("Unknown choice.")

        next_node = self._scenario.node(choice.next_id)
        session.path.append(PathEntry(node_id=node.id, choice_id=choice.id))

        if next_node.type == "outcome":
            branch = self._pick_outcome(next_node)
            session.outcome_next = branch.next_id
            session.outcome_condition = branch.condition
            session.node_id = next_node.id
            return Step(node=next_node)

        session.node_id = next_node.id
        session.finished = next_node.is_ending
        return Step(node=next_node)

    def resolve_outcome(self, session: Session, node_id: str) -> Step:
        """Reveal the branch that was selected for an outcome fork."""
        if session.finished:
            raise StaleAction("This run is already finished.")

        node = self.current_node(session)
        if node.id != node_id or node.type != "outcome":
            raise StaleAction("This outcome is no longer active.")
        if session.outcome_next is None or session.outcome_condition is None:
            raise StaleAction("No outcome has been selected yet.")

        next_node = self._scenario.node(session.outcome_next)
        resolved = OutcomeBranch(
            condition=session.outcome_condition,
            next_id=session.outcome_next,
        )

        session.outcome_next = None
        session.outcome_condition = None
        session.node_id = next_node.id
        session.finished = next_node.is_ending
        return Step(node=next_node, resolved_outcome=resolved)

    def _pick_outcome(self, node: Node) -> OutcomeBranch:
        if not node.outcomes:
            raise StaleAction(f"Outcome node {node.id!r} has no branches.")
        if self._forced_outcome is None:
            index = self._rng(len(node.outcomes))
        else:
            index = self._forced_outcome % len(node.outcomes)
        return node.outcomes[index]
