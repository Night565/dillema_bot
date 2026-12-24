"""Telegram handlers wiring the scenario engine to chat messages."""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, FSInputFile, LinkPreviewOptions, Message

from . import render
from .engine import DilemmaEngine, Session, StaleAction, Step
from .scenario import Node, Scenario, ScenarioError
from .storage import SessionStore

logger = logging.getLogger(__name__)
_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)

HELP_TEXT = (
    "<b>How to play</b>\n\n"
    "The story unfolds one decision at a time. Read the scene and tap one of the "
    "options under the message.\n\n"
    "<b>Commands</b>\n"
    "/start — begin or restart a run\n"
    "/about — context, sources, and the fiction notice\n"
    "/principles — browse the ACM principles used here\n"
    "/help — this message\n\n"
    "Your progress is stored locally, so the buttons on the latest message keep working "
    "after a bot restart. /start or /restart always begins a fresh run."
)


async def cmd_start(message: Message, engine: DilemmaEngine, store: SessionStore) -> None:
    if message.from_user is None:
        return
    await _start_run(message, engine, store, user_id=message.from_user.id)


async def cmd_restart(message: Message, engine: DilemmaEngine, store: SessionStore) -> None:
    if message.from_user is None:
        return
    await _start_run(message, engine, store, user_id=message.from_user.id)


async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT, link_preview_options=_NO_PREVIEW)


async def cmd_about(message: Message, scenario: Scenario) -> None:
    await _send_rendered(message, render.render_about(scenario))


async def cmd_principles(message: Message, scenario: Scenario) -> None:
    await _send_rendered(message, render.render_principles_list(scenario))


async def on_choice(
    callback: CallbackQuery,
    engine: DilemmaEngine,
    store: SessionStore,
) -> None:
    message = _message_of(callback)
    if message is None:
        await callback.answer("This message is no longer available.", show_alert=True)
        return

    session = store.get(message.chat.id, callback.from_user.id)
    if session is None:
        await callback.answer("Your run has expired. Send /start to begin again.", show_alert=True)
        return

    parts = callback.data.split(":") if callback.data else []
    if len(parts) != 3:
        await callback.answer("Malformed action.", show_alert=True)
        return
    _, node_id, choice_id = parts

    try:
        node = engine.current_node(session)
        if node.id != node_id or node.type != "decision":
            raise StaleAction("Choice from an earlier step.")
        choice = next((item for item in node.choices if item.id == choice_id), None)
        if choice is None:
            raise StaleAction("Unknown choice.")
        step = engine.choose(session, node_id, choice_id)
    except StaleAction:
        await callback.answer(
            "This choice is no longer available. Send /start to restart.", show_alert=True
        )
        return

    store.put(session)
    await callback.answer()
    await _mark_message(message, f"✅ <i>You chose: {render.esc(choice.text)}</i>")
    await _send_step(message, step, session, engine)


async def on_outcome(
    callback: CallbackQuery,
    engine: DilemmaEngine,
    store: SessionStore,
) -> None:
    message = _message_of(callback)
    if message is None:
        await callback.answer("This message is no longer available.", show_alert=True)
        return

    session = store.get(message.chat.id, callback.from_user.id)
    if session is None:
        await callback.answer("Your run has expired. Send /start to begin again.", show_alert=True)
        return

    parts = callback.data.split(":") if callback.data else []
    if len(parts) != 2:
        await callback.answer("Malformed action.", show_alert=True)
        return
    node_id = parts[1]

    try:
        step = engine.resolve_outcome(session, node_id)
    except StaleAction:
        await callback.answer(
            "This outcome is no longer active. Send /start to restart.", show_alert=True
        )
        return

    store.put(session)
    await callback.answer()

    condition = step.resolved_outcome.condition if step.resolved_outcome else ""
    if condition:
        await _mark_message(message, f"➡️ <i>{render.esc(condition)}</i>")
    await _send_step(message, step, session, engine)


async def on_restart(
    callback: CallbackQuery,
    engine: DilemmaEngine,
    store: SessionStore,
) -> None:
    message = _message_of(callback)
    if message is None:
        await callback.answer("This message is no longer available.", show_alert=True)
        return
    await _remove_keyboard(message)
    await callback.answer()
    await _start_run(message, engine, store, user_id=callback.from_user.id)


async def on_about(callback: CallbackQuery, scenario: Scenario) -> None:
    message = _message_of(callback)
    if message is None:
        await callback.answer("This message is no longer available.", show_alert=True)
        return
    await callback.answer()
    await _send_rendered(message, render.render_about(scenario))


async def on_principles(callback: CallbackQuery, scenario: Scenario) -> None:
    message = _message_of(callback)
    if message is None:
        await callback.answer("This message is no longer available.", show_alert=True)
        return
    await callback.answer()
    await _send_rendered(message, render.render_principles_list(scenario))


async def on_principle(callback: CallbackQuery, scenario: Scenario) -> None:
    message = _message_of(callback)
    if message is None:
        await callback.answer("This message is no longer available.", show_alert=True)
        return
    principle_id = (callback.data or "").split(":", 1)[1]
    try:
        principle = scenario.principle(principle_id)
    except ScenarioError:
        await callback.answer("Unknown principle.", show_alert=True)
        return
    await callback.answer()
    await _send_rendered(message, render.render_principle(principle))


async def on_other_message(message: Message) -> None:
    await message.answer(
        "Send /start to play, or /help for the list of commands.",
        link_preview_options=_NO_PREVIEW,
    )


async def _start_run(
    message: Message,
    engine: DilemmaEngine,
    store: SessionStore,
    *,
    user_id: int,
) -> None:
    """Start a fresh run for an explicit user.

    ``user_id`` cannot be taken from ``message.from_user``: when this is called
    from a callback, the message was sent by the bot, not by the player.
    """
    chat_id = message.chat.id
    store.delete(chat_id, user_id)
    session = engine.start(chat_id, user_id)
    store.put(session)
    node = engine.current_node(session)
    await _send_scene_image(message, node)
    await _send_scene_voice(message, node)
    await _send_rendered(message, render.render_start(engine.scenario, node))


async def _send_step(
    target: Message,
    step: Step,
    session: Session,
    engine: DilemmaEngine,
) -> None:
    notice = step.resolved_outcome.condition if step.resolved_outcome else None
    await _send_scene_image(target, step.node)
    await _send_scene_voice(target, step.node)
    if step.node.is_ending:
        rendered = render.render_ending(engine.scenario, step.node, session, outcome_notice=notice)
    else:
        rendered = render.render_node(step.node, outcome_notice=notice)
    await _send_rendered(target, rendered)


async def _send_scene_image(target: Message, node: Node) -> None:
    """Send the illustration for a scene, if the scenario defines one."""
    if node.image is None:
        return
    try:
        await target.answer_photo(FSInputFile(node.image))
    except (TelegramBadRequest, OSError) as exc:
        logger.warning("Could not send image for node %s: %s", node.id, exc)


async def _send_scene_voice(target: Message, node: Node) -> None:
    """Send the narration for a scene, if the scenario defines one."""
    if node.voice is None:
        return
    try:
        await target.answer_voice(FSInputFile(node.voice))
    except (TelegramBadRequest, OSError) as exc:
        logger.warning("Could not send voice for node %s: %s", node.id, exc)


async def _send_rendered(target: Message, rendered: render.Rendered) -> None:
    for text, keyboard in rendered.chunks():
        await target.answer(text, reply_markup=keyboard, link_preview_options=_NO_PREVIEW)


async def _mark_message(message: Message, marker: str) -> None:
    """Disable the answered message's keyboard and record the chosen option."""
    base = message.html_text or ""
    if not base:
        await _remove_keyboard(message)
        return
    try:
        await message.edit_text(
            f"{base}\n\n{marker}",
            reply_markup=None,
            link_preview_options=_NO_PREVIEW,
        )
    except TelegramBadRequest as exc:
        logger.debug("Could not annotate message %s: %s", message.message_id, exc)
        await _remove_keyboard(message)


async def _remove_keyboard(message: Message) -> None:
    try:
        await message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest as exc:
        logger.debug("Could not clear keyboard on message %s: %s", message.message_id, exc)


def _message_of(callback: CallbackQuery) -> Message | None:
    message = callback.message
    if isinstance(message, Message):
        return message
    return None


def build_router() -> Router:
    """Create a fresh router with all handlers registered.

    A factory (instead of a module-level singleton) lets tests and future
    multi-bot setups attach the same handlers to independent dispatchers.
    """
    router = Router(name="dilemma")
    router.message.register(cmd_start, CommandStart())
    router.message.register(cmd_restart, Command("restart"))
    router.message.register(cmd_help, Command("help"))
    router.message.register(cmd_about, Command("about"))
    router.message.register(cmd_principles, Command("principles"))
    router.callback_query.register(on_choice, F.data.startswith("choice:"))
    router.callback_query.register(on_outcome, F.data.startswith("outcome:"))
    router.callback_query.register(on_restart, F.data == "restart")
    router.callback_query.register(on_about, F.data == "about")
    router.callback_query.register(on_principles, F.data == "principles")
    router.callback_query.register(on_principle, F.data.startswith("principle:"))
    router.message.register(on_other_message, F.chat.type == "private")
    return router
