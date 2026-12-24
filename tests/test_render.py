from __future__ import annotations

import html
import re

import pytest

from neuralink_bot import render
from neuralink_bot.engine import PathEntry, Session
from neuralink_bot.scenario import Scenario

TAG_RE = re.compile(r"<(/?)([A-Za-z][A-Za-z0-9-]*)(?:\s[^>]*)?>")


def assert_balanced(markup: str) -> None:
    stack: list[str] = []
    for match in TAG_RE.finditer(markup):
        closing, name = match.group(1) == "/", match.group(2).lower()
        if closing:
            assert stack, f"unexpected closing tag </{name}>"
            assert stack[-1] == name, f"mismatched </{name}>, open={stack}"
            stack.pop()
        else:
            stack.append(name)
    assert not stack, f"unclosed tags: {stack}"


def visible(markup: str) -> str:
    return " ".join(html.unescape(TAG_RE.sub("", markup)).split())


def test_split_html_keeps_chunks_under_limit() -> None:
    original = "<b>" + ("word " * 700).strip() + "</b>"
    chunks = render.split_html(original, 300)

    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk) <= 300
        assert_balanced(chunk)
    assert visible(" ".join(chunks)) == visible(original)


def test_split_html_reopens_formatting() -> None:
    chunks = render.split_html("<b>" + ("alpha beta " * 100).strip() + "</b>", 300)

    assert len(chunks) > 1
    assert all(chunk.startswith("<b>") for chunk in chunks)
    assert all(chunk.endswith("</b>") for chunk in chunks)


def test_split_html_keeps_links_intact() -> None:
    text = '<a href="https://example.com/a?b=1&amp;c=2">' + ("read the code " * 60).strip() + "</a>"
    chunks = render.split_html(text, 300)

    assert len(chunks) > 1
    for chunk in chunks:
        assert_balanced(chunk)
        assert '<a href="https://example.com/a?b=1&amp;c=2">' in chunk
    assert visible(" ".join(chunks)) == visible(text)


def test_split_html_plain_text() -> None:
    chunks = render.split_html("x" * 1000, 300)
    assert all(len(chunk) <= 300 for chunk in chunks)
    assert "".join(chunks) == "x" * 1000


def test_paginate_splits_at_block_boundaries() -> None:
    blocks = [f"block-{index:02d} " + "x" * 100 for index in range(40)]
    messages = render.paginate(blocks, 300)

    assert all(len(message) <= 300 for message in messages)
    joined = "\n\n".join(messages)
    for block in blocks:
        assert block in joined


def test_paginate_handles_oversized_block() -> None:
    blocks = ["short", "<b>" + ("long " * 500).strip() + "</b>", "tail"]
    messages = render.paginate(blocks, 300)

    assert messages[0] == "short"
    assert messages[-1] == "tail"
    assert all(len(message) <= 300 for message in messages)
    assert all(render.split_html(message, 300) for message in messages)


def test_render_node_rejects_ending(scenario) -> None:
    ending = scenario.ending_nodes()[0]
    with pytest.raises(ValueError):
        render.render_node(ending)


def test_render_outcome_fork(scenario) -> None:
    node = scenario.node("early_deployment")
    rendered = render.render_node(node)

    assert "Outcome" in rendered.chunks()[0][0]
    assert "not your choice" in rendered.chunks()[0][0]
    assert rendered.keyboard is not None
    button = rendered.keyboard.inline_keyboard[0][0]
    assert button.callback_data == "outcome:early_deployment"


def test_render_outcome_notice(scenario) -> None:
    node = scenario.node("deployment_success")
    rendered = render.render_node(node, outcome_notice="The decoder worked.")
    assert "Outcome: The decoder worked." in rendered.chunks()[0][0]


def test_all_endings_render(scenario: Scenario) -> None:
    for ending in scenario.ending_nodes():
        session = Session(chat_id=1, user_id=1, node_id=ending.id, finished=True)
        rendered = render.render_ending(scenario, ending, session)
        chunks = rendered.chunks()

        assert chunks
        assert all(len(text) <= render.SAFE_LIMIT for text, _ in chunks)
        assert all(keyboard is None for _, keyboard in chunks[:-1])
        assert chunks[-1][1] is not None

        full = "\n".join(text for text, _ in chunks)
        assert ending.title in full
        assert ending.text in full
        assert "ACM Code of Ethics analysis" in full
        assert "Your path" not in full
        for evaluation in ending.evaluations:
            assert evaluation.principle_id in full
            assert evaluation.application in full
        assert "not a score" in full
        assert "Sources" not in full
        assert "acm.org" not in full


def test_ending_includes_path_recap(scenario) -> None:
    ending = scenario.node("ending_05_corrected_release")
    session = Session(
        chat_id=1,
        user_id=1,
        node_id=ending.id,
        path=[
            _entry("start", "deploy_now"),
            _entry("consent_and_review", "wait_for_review"),
            _entry("review_delay", "deploy_corrected"),
        ],
        finished=True,
    )
    rendered = render.render_ending(scenario, ending, session)
    full = "\n".join(text for text, _ in rendered.chunks())

    assert "Deploy the update now" in full
    assert "Wait 72 hours for review" in full
    assert "Run the corrected update" in full


def test_principle_pages(scenario) -> None:
    for principle in scenario.principles.values():
        rendered = render.render_principle(principle)
        full = "\n".join(text for text, _ in rendered.chunks())
        assert principle.id in full
        assert principle.meaning in full
        assert principle.application_to_story in full
        assert rendered.keyboard is not None


def test_about_page(scenario) -> None:
    rendered = render.render_about(scenario)
    full = "\n".join(text for text, _ in rendered.chunks())

    assert scenario.title in full
    assert scenario.fiction_notice in full
    assert "Reading the analysis" not in full
    assert "Sources" not in full
    assert "acm.org" not in full
    assert rendered.keyboard is not None


def test_principles_list(scenario) -> None:
    rendered = render.render_principles_list(scenario)
    assert str(len(scenario.principles)) in rendered.chunks()[0][0]
    buttons = [button for row in rendered.keyboard.inline_keyboard for button in row]
    assert any(button.callback_data.startswith("principle:") for button in buttons)


def test_escaping() -> None:
    assert render.esc("<b>&</b>") == "&lt;b&gt;&amp;&lt;/b&gt;"


def test_assessment_labels_cover_values(scenario) -> None:
    for value in scenario.assessment_values:
        emoji, label = render.assessment_label(value)
        assert label
        assert emoji in {"✅", "❌", "⚠️", "•"}
    assert render.assessment_label("violated") == ("❌", "Violated")


def _entry(node_id: str, choice_id: str) -> PathEntry:
    return PathEntry(node_id=node_id, choice_id=choice_id)
