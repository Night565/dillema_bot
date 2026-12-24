"""Inline keyboards for the dilemma flow."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from .scenario import Node, Scenario


def _shorten(text: str, limit: int = 34) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip(" ,.;:") + "…"


def choices(node: Node) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for choice in node.choices:
        builder.button(
            text=choice.text,
            callback_data=f"choice:{node.id}:{choice.id}",
        )
    builder.adjust(1)
    return builder.as_markup()


def start_choices(node: Node) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for choice in node.choices:
        builder.button(
            text=choice.text,
            callback_data=f"choice:{node.id}:{choice.id}",
        )
    builder.adjust(1)
    builder.row(_button("📜 ACM Code of Ethics", "principles"))
    return builder.as_markup()


def outcome_continue(node: Node) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="See what happens →", callback_data=f"outcome:{node.id}")
    return builder.as_markup()


def ending(scenario: Scenario, node: Node) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for evaluation in node.evaluations:
        principle = scenario.principle(evaluation.principle_id)
        builder.button(
            text=_shorten(f"{principle.id} · {principle.official_title.rstrip('.')}", 62),
            callback_data=f"principle:{principle.id}",
        )
    builder.adjust(2)
    builder.row(
        _button("🔁 Play again", "restart"),
        _button("ℹ️ About", "about"),
    )
    return builder.as_markup()


def about() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        _button("📚 ACM principles", "principles"),
        _button("▶️ Start", "restart"),
    )
    return builder.as_markup()


def principles_list(scenario: Scenario) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for principle in scenario.principles.values():
        builder.button(
            text=_shorten(f"{principle.id} · {principle.official_title.rstrip('.')}", 62),
            callback_data=f"principle:{principle.id}",
        )
    builder.adjust(2)
    builder.row(_button("⬅️ Back", "about"))
    return builder.as_markup()


def principle_detail(principle_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(_button("⬅️ All principles", "principles"))
    return builder.as_markup()


def _button(text: str, callback_data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=callback_data)
