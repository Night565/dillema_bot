from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from aiogram import Bot, Dispatcher
from aiogram.types import CallbackQuery, Chat, Message, Update, User

from neuralink_bot.engine import DilemmaEngine
from neuralink_bot.handlers import build_router
from neuralink_bot.storage import MemorySessionStore

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def make_message(text: str, message_id: int = 1, chat_id: int = 7, user_id: int = 7) -> Message:
    return Message(
        message_id=message_id,
        date=NOW,
        chat=Chat(id=chat_id, type="private"),
        from_user=User(id=user_id, is_bot=False, first_name="Test"),
        text=text,
    )


def bot_message(text: str, message_id: int = 1, chat_id: int = 7) -> Message:
    """A message sent by the bot itself, as seen inside a callback query."""
    return Message(
        message_id=message_id,
        date=NOW,
        chat=Chat(id=chat_id, type="private"),
        from_user=User(id=999, is_bot=True, first_name="Bot"),
        text=text,
    )


def message_update(update_id: int, message: Message) -> Update:
    return Update(update_id=update_id, message=message)


def callback_update(update_id: int, data: str, message: Message, user_id: int = 7) -> Update:
    return Update(
        update_id=update_id,
        callback_query=CallbackQuery(
            id=f"cb-{update_id}",
            from_user=User(id=user_id, is_bot=False, first_name="Test"),
            chat_instance="chat-instance",
            message=message,
            data=data,
        ),
    )


@pytest.fixture
def telegram(monkeypatch):
    sent: list[SimpleNamespace] = []
    photos: list[object] = []
    voices: list[object] = []
    order: list[str] = []
    edits: list[str] = []
    alerts: list[tuple[str | None, bool | None]] = []

    async def fake_answer(self, text, **kwargs):
        sent.append(SimpleNamespace(text=text, keyboard=kwargs.get("reply_markup")))
        order.append("text")
        return None

    async def fake_answer_photo(self, photo, **kwargs):
        photos.append(photo)
        order.append("photo")
        return None

    async def fake_answer_voice(self, voice, **kwargs):
        voices.append(voice)
        order.append("voice")
        return None

    async def fake_edit_text(self, text, **kwargs):
        edits.append(text)
        return None

    async def fake_edit_markup(self, **kwargs):
        return None

    async def fake_callback_answer(self, text=None, show_alert=None, **kwargs):
        alerts.append((text, show_alert))
        return None

    monkeypatch.setattr(Message, "answer", fake_answer)
    monkeypatch.setattr(Message, "answer_photo", fake_answer_photo)
    monkeypatch.setattr(Message, "answer_voice", fake_answer_voice)
    monkeypatch.setattr(Message, "edit_text", fake_edit_text)
    monkeypatch.setattr(Message, "edit_reply_markup", fake_edit_markup)
    monkeypatch.setattr(CallbackQuery, "answer", fake_callback_answer)
    return SimpleNamespace(
        sent=sent, photos=photos, voices=voices, order=order, edits=edits, alerts=alerts
    )


@pytest.fixture
def app(scenario):
    dispatcher = Dispatcher()
    store = MemorySessionStore()
    engine = DilemmaEngine(scenario, forced_outcome=0)
    dispatcher["scenario"] = scenario
    dispatcher["store"] = store
    dispatcher["engine"] = engine
    dispatcher.include_router(build_router())
    return SimpleNamespace(dp=dispatcher, store=store, engine=engine)


@pytest.fixture
def bot():
    instance = Bot(token="7:TEST")
    yield instance
    asyncio.run(instance.session.close())


def feed(app, bot, update: Update) -> None:
    asyncio.run(app.dp.feed_update(bot, update))


def test_start_and_play_through_to_ending(app, bot, telegram) -> None:
    feed(app, bot, message_update(1, make_message("/start")))

    assert telegram.sent
    assert "ACM Code of Ethics" in telegram.sent[-1].text
    assert "Decision" in telegram.sent[-1].text
    assert telegram.sent[-1].keyboard is not None
    start_buttons = [
        button
        for row in telegram.sent[-1].keyboard.inline_keyboard
        for button in row
    ]
    assert any(button.callback_data == "principles" for button in start_buttons)
    assert len(telegram.photos) == 1
    assert len(telegram.voices) == 1
    assert telegram.order[:3] == ["photo", "voice", "text"]
    assert app.store.get(7, 7).node_id == "start"

    feed(
        app,
        bot,
        callback_update(2, "choice:start:deploy_now", make_message("scene", message_id=2)),
    )
    assert app.store.get(7, 7).node_id == "consent_and_review"
    assert "informed consent" in telegram.sent[-1].text
    assert telegram.edits and "You chose: Deploy the update now" in telegram.edits[-1]

    feed(
        app,
        bot,
        callback_update(
            3,
            "choice:consent_and_review:wait_for_review",
            make_message("scene", message_id=3),
        ),
    )
    assert app.store.get(7, 7).node_id == "review_delay"

    feed(
        app,
        bot,
        callback_update(
            4,
            "choice:review_delay:deploy_corrected",
            make_message("scene", message_id=4),
        ),
    )
    session = app.store.get(7, 7)
    assert session is not None
    assert session.node_id == "ending_05_corrected_release"
    assert session.finished

    transcript = "\n".join(item.text for item in telegram.sent)
    assert "ACM Code of Ethics analysis" in transcript
    assert "Your path" in transcript
    assert telegram.sent[-1].keyboard is not None
    assert len(telegram.photos) == 4
    assert len(telegram.voices) == 4


def test_outcome_fork_continue(app, bot, telegram) -> None:
    feed(app, bot, message_update(1, make_message("/start")))
    feed(
        app,
        bot,
        callback_update(2, "choice:start:deploy_now", make_message("scene", message_id=2)),
    )
    feed(
        app,
        bot,
        callback_update(
            3,
            "choice:consent_and_review:skip_review",
            make_message("scene", message_id=3),
        ),
    )

    assert app.store.get(7, 7).node_id == "early_deployment"
    assert "Outcome" in telegram.sent[-1].text

    feed(
        app,
        bot,
        callback_update(4, "outcome:early_deployment", make_message("scene", message_id=4)),
    )

    assert app.store.get(7, 7).node_id == "deployment_success"
    assert "The decoder works" in telegram.sent[-1].text
    assert "Outcome: The decoder interprets" in telegram.sent[-1].text
    assert len(telegram.photos) == 4
    assert len(telegram.voices) == 4


def test_stale_choice_is_rejected(app, bot, telegram) -> None:
    feed(app, bot, message_update(1, make_message("/start")))
    stale = callback_update(2, "choice:start:deploy_now", make_message("scene", message_id=2))
    feed(app, bot, stale)
    feed(app, bot, stale)

    assert app.store.get(7, 7).node_id == "consent_and_review"
    assert telegram.alerts[-1][1] is True
    assert "no longer available" in (telegram.alerts[-1][0] or "")


def test_missing_session_is_reported(app, bot, telegram) -> None:
    feed(
        app,
        bot,
        callback_update(
            1,
            "choice:start:deploy_now",
            make_message("scene"),
            user_id=99,
        ),
    )

    assert telegram.alerts[-1][1] is True
    assert "expired" in (telegram.alerts[-1][0] or "")


def test_malformed_callback_is_rejected(app, bot, telegram) -> None:
    feed(app, bot, message_update(1, make_message("/start")))
    feed(
        app,
        bot,
        callback_update(2, "choice:start", make_message("scene")),
    )
    assert telegram.alerts[-1] == ("Malformed action.", True)


def test_restart_starts_a_new_run(app, bot, telegram) -> None:
    feed(app, bot, message_update(1, make_message("/start")))
    feed(
        app,
        bot,
        callback_update(2, "choice:start:pause_report", make_message("scene", message_id=2)),
    )
    assert app.store.get(7, 7).node_id == "pause_report_path"

    feed(
        app,
        bot,
        callback_update(3, "restart", bot_message("scene", message_id=3)),
    )

    session = app.store.get(7, 7)
    assert session is not None
    assert session.node_id == "start"
    assert not session.finished
    assert app.store.get(7, 999) is None
    assert "Decision" in telegram.sent[-1].text


def test_restart_then_choose_first_scene(app, bot, telegram) -> None:
    feed(app, bot, message_update(1, make_message("/start")))
    feed(
        app,
        bot,
        callback_update(2, "choice:start:pause_report", bot_message("scene", message_id=2)),
    )
    feed(
        app,
        bot,
        callback_update(
            3,
            "choice:pause_report_path:keep_update_blocked",
            bot_message("scene", message_id=3),
        ),
    )
    assert app.store.get(7, 7).finished

    feed(
        app,
        bot,
        callback_update(4, "restart", bot_message("scene", message_id=4)),
    )
    feed(
        app,
        bot,
        callback_update(5, "choice:start:deploy_now", bot_message("scene", message_id=5)),
    )

    session = app.store.get(7, 7)
    assert session is not None
    assert session.node_id == "consent_and_review"
    assert not any("no longer available" in (text or "") for text, _ in telegram.alerts)
    assert app.store.get(7, 999) is None


def test_principle_page_does_not_need_session(app, bot, telegram) -> None:
    feed(
        app,
        bot,
        callback_update(1, "principle:1.2", make_message("scene")),
    )

    assert "Avoid harm" in telegram.sent[-1].text
    assert "Official meaning" in telegram.sent[-1].text


def test_commands(app, bot, telegram) -> None:
    feed(app, bot, message_update(1, make_message("/help")))
    assert "How to play" in telegram.sent[-1].text

    feed(app, bot, message_update(2, make_message("/about")))
    assert "What this is" in telegram.sent[-1].text

    feed(app, bot, message_update(3, make_message("/principles")))
    assert "ACM Code of Ethics" in telegram.sent[-1].text
