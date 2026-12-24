"""Turning scenario nodes into Telegram-ready HTML messages."""

from __future__ import annotations

import html
import re
from collections.abc import Iterable
from dataclasses import dataclass

from aiogram.types import InlineKeyboardMarkup

from . import keyboards
from .engine import Session
from .scenario import Evaluation, Node, Principle, Scenario

TELEGRAM_LIMIT = 4096
SAFE_LIMIT = 3800

_TAG_RE = re.compile(r"</?([A-Za-z][A-Za-z0-9-]*)(?:\s[^>]*)?>")

_ASSESSMENTS: dict[str, tuple[str, str]] = {
    "violated": ("❌", "Violated"),
    "respected": ("✅", "Respected"),
    "respected_in_response_to_incident": (
        "✅",
        "Respected in the response to the incident",
    ),
    "respected_in_follow_up": ("✅", "Respected in follow-up"),
    "respected_in_remediation": ("✅", "Respected in remediation"),
    "partially_respected_pending_fixes": ("⚠️", "Partially respected (pending fixes)"),
    "respected_with_continuous_reassessment": (
        "✅",
        "Respected with continuous reassessment",
    ),
    "respected_if_safeguards_are_effective": (
        "⚠️",
        "Respected if safeguards are effective",
    ),
    "respected_if_controls_work": ("⚠️", "Respected if controls work"),
}


def esc(value: str) -> str:
    """Escape text for Telegram's HTML parse mode."""
    return html.escape(value, quote=False)


def assessment_label(value: str) -> tuple[str, str]:
    return _ASSESSMENTS.get(value, ("•", value.replace("_", " ").capitalize()))


@dataclass(frozen=True, slots=True)
class Rendered:
    """A logical message: content blocks plus the keyboard for its last chunk."""

    blocks: tuple[str, ...]
    keyboard: InlineKeyboardMarkup | None = None

    def chunks(self, limit: int = SAFE_LIMIT) -> list[tuple[str, InlineKeyboardMarkup | None]]:
        texts = paginate(self.blocks, limit)
        if not texts:
            return []
        return [
            (text, self.keyboard if index == len(texts) - 1 else None)
            for index, text in enumerate(texts)
        ]


def paginate(blocks: Iterable[str], limit: int = SAFE_LIMIT) -> list[str]:
    """Join blocks with blank lines, splitting only at block boundaries when possible."""
    messages: list[str] = []
    current = ""
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        if len(block) > limit:
            if current:
                messages.append(current)
                current = ""
            messages.extend(split_html(block, limit))
            continue
        candidate = f"{current}\n\n{block}" if current else block
        if len(candidate) <= limit:
            current = candidate
        else:
            messages.append(current)
            current = block
    if current:
        messages.append(current)
    return messages


def split_html(text: str, limit: int = SAFE_LIMIT) -> list[str]:
    """Split HTML into chunks of at most ``limit`` characters.

    Formatting tags that cross a chunk boundary are closed at the end of one
    chunk and reopened at the start of the next, so every chunk stays valid.
    """
    chunker = _HtmlChunker(limit)
    position = 0
    for match in _TAG_RE.finditer(text):
        chunker.add_text(text[position : match.start()])
        tag = match.group(0)
        chunker.add_tag(tag, closing=tag.startswith("</"), name=match.group(1).lower())
        position = match.end()
    chunker.add_text(text[position:])
    return chunker.finish()


class _HtmlChunker:
    def __init__(self, limit: int) -> None:
        self.limit = max(limit, 200)
        self.chunks: list[str] = []
        self._buffer: list[str] = []
        self._length = 0
        self._open: list[tuple[str, str]] = []

    def _closers(self) -> str:
        return "".join(f"</{name}>" for name, _ in reversed(self._open))

    def _reserve(self) -> int:
        return sum(len(f"</{name}>") for name, _ in self._open)

    def add_text(self, text: str) -> None:
        while text:
            space = self.limit - self._length - self._reserve()
            if space <= 0:
                self._flush()
                continue
            if len(text) <= space:
                self._buffer.append(text)
                self._length += len(text)
                return
            cut = text.rfind(" ", 0, space)
            if cut <= 0:
                cut = space
            self._buffer.append(text[:cut])
            self._length += cut
            text = text[cut:].lstrip()
            self._flush()

    def add_tag(self, tag: str, *, closing: bool, name: str) -> None:
        if closing:
            if self._open and self._open[-1][0] == name:
                self._open.pop()
            self._buffer.append(tag)
            self._length += len(tag)
        else:
            self._buffer.append(tag)
            self._length += len(tag)
            self._open.append((name, tag))

    def _flush(self) -> None:
        if not self._buffer:
            return
        self.chunks.append("".join(self._buffer) + self._closers())
        self._buffer = [tag for _, tag in self._open]
        self._length = sum(len(tag) for tag in self._buffer)

    def finish(self) -> list[str]:
        self._buffer.append(self._closers())
        self.chunks.append("".join(self._buffer))
        return [chunk for chunk in self.chunks if _TAG_RE.sub("", chunk).strip()]


def render_start(scenario: Scenario, node: Node) -> Rendered:
    blocks = (
        f"🧠 <b>{esc(scenario.title)}</b>\n<i>{esc(scenario.fiction_notice)}</i>",
        _acm_code_block(scenario),
        _decision_block(node),
    )
    return Rendered(blocks, keyboards.start_choices(node))


def render_node(
    node: Node,
    *,
    outcome_notice: str | None = None,
) -> Rendered:
    if node.is_ending:
        raise ValueError("Use render_ending() for terminal nodes.")

    blocks: list[str] = []
    if outcome_notice:
        blocks.append(f"<i>Outcome: {esc(outcome_notice)}</i>")

    if node.type == "decision":
        blocks.append(_decision_block(node))
        keyboard = keyboards.choices(node)
    else:
        blocks.append(f"⏳ <b>Outcome</b>\n\n{esc(node.text)}")
        blocks.append(
            "<i>This fork is not your choice — the scenario determines what happens next.</i>"
        )
        keyboard = keyboards.outcome_continue(node)

    return Rendered(tuple(blocks), keyboard)


def render_ending(
    scenario: Scenario,
    node: Node,
    session: Session,
    *,
    outcome_notice: str | None = None,
) -> Rendered:
    blocks: list[str] = []
    if outcome_notice:
        blocks.append(f"<i>Outcome: {esc(outcome_notice)}</i>")

    blocks.append(f"🏁 <b>{esc(node.title or 'Ending')}</b>\n\n{esc(node.text)}")

    path = describe_path(scenario, session)
    if path:
        lines = "\n".join(f"{index}. {esc(label)}" for index, label in enumerate(path, 1))
        blocks.append(f"<b>Your path</b>\n{lines}")

    blocks.append(
        "<b>ACM Code of Ethics analysis</b>\n"
        "<i>How this branch relates to the principles involved.</i>"
    )
    for evaluation in node.evaluations:
        blocks.append(_evaluation_block(scenario, evaluation))

    blocks.append(_disclaimer_block())

    return Rendered(tuple(blocks), keyboards.ending(scenario, node))


def render_about(scenario: Scenario) -> Rendered:
    blocks = (
        f"🧠 <b>{esc(scenario.title)}</b>\n\n<i>{esc(scenario.fiction_notice)}</i>",
        "<b>What this is</b>\n"
        "An interactive ethics dilemma built on the ACM Code of Ethics. You play a "
        "software engineer on a brain-computer-interface trial and make release "
        "decisions that affect a participant, the team, and future trials.",
        "<b>How it works</b>\n"
        "Pick one option at each decision point. Most steps follow your choices; one "
        "fork is resolved by the scenario itself, because real incidents are not "
        "always decided by the engineer. Every ending adds an analysis of the ACM "
        "principles involved.",
    )
    return Rendered(blocks, keyboards.about())


def render_principles_list(scenario: Scenario) -> Rendered:
    blocks = (
        "📚 <b>ACM Code of Ethics — principles in this scenario</b>\n"
        f"{len(scenario.principles)} principles shape the endings. Tap one to read its "
        "official meaning and how the story applies it.",
    )
    return Rendered(blocks, keyboards.principles_list(scenario))


def render_principle(principle: Principle) -> Rendered:
    blocks = (
        f"<b>{esc(principle.id)} · {esc(principle.official_title)}</b>\n"
        f"<i>{esc(principle.section)}</i>",
        f"<b>Official meaning</b>\n{esc(principle.meaning)}",
        f"<b>In this scenario</b>\n{esc(principle.application_to_story)}",
    )
    return Rendered(blocks, keyboards.principle_detail(principle.id))


def describe_path(scenario: Scenario, session: Session) -> list[str]:
    labels: list[str] = []
    for entry in session.path:
        node = scenario.nodes.get(entry.node_id)
        if node is None:
            continue
        choice = next((item for item in node.choices if item.id == entry.choice_id), None)
        if choice is not None:
            labels.append(choice.text)
    return labels


def _acm_code_block(scenario: Scenario) -> str:
    lines = [
        "📜 <b>ACM Code of Ethics</b>",
        f"<i>This dilemma is assessed against {len(scenario.principles)} principles "
        "from the ACM Code of Ethics:</i>",
    ]
    sections: dict[str, list[Principle]] = {}
    for principle in scenario.principles.values():
        sections.setdefault(principle.section, []).append(principle)
    for section, principles in sections.items():
        lines.append(f"<b>{esc(section)}</b>")
        for principle in principles:
            title = principle.official_title.rstrip(".")
            lines.append(f"• <b>{esc(principle.id)}</b> · {esc(title)}")
    lines.append(
        "<i>Tap “ACM Code of Ethics” below to read each principle and how it applies "
        "to the story.</i>"
    )
    return "\n".join(lines)


def _decision_block(node: Node) -> str:
    return f"🎬 <b>Decision</b>\n\n{esc(node.text)}"


def _evaluation_block(scenario: Scenario, evaluation: Evaluation) -> str:
    principle = scenario.principle(evaluation.principle_id)
    emoji, label = assessment_label(evaluation.assessment)
    title = principle.official_title.rstrip(".")
    return (
        f"{emoji} <b>{esc(principle.id)} · {esc(title)}</b> — {esc(label)}\n"
        f"<i>{esc(principle.section)}</i>\n"
        f"{esc(evaluation.application)}"
    )


def _disclaimer_block() -> str:
    return (
        "<i>These labels are this scenario's own interpretations, not a score or a legal "
        "finding. A participant's consent does not remove the developer's duty to disclose "
        "known limitations and follow safety and review processes.</i>"
    )
