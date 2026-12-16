from __future__ import annotations

import json

import gradio as gr
import pytest

import app
from fake_api import COMPLETED, NEEDS_INPUT, PLAN_READY, QUOTE, FakeAPI, task


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch):
    def install(reads, key="sk-test"):
        api = FakeAPI(reads)
        client = api.client(api_key=key)
        monkeypatch.setattr(app, "make_client", lambda _key: client)
        monkeypatch.setattr(app.time, "sleep", lambda _s: None)
        return api

    return install


def test_plan_streams_until_the_price_and_spends_nothing(fake) -> None:
    api = fake([task("planning"), PLAN_READY])
    steps = list(app.plan_video("sk-test", "How bees make honey", 30, "vertical"))

    assert api.body(0) == {"brief": "How bees make honey", "auto_generate": False, "options": {"seconds": 30, "aspect": "vertical"}}
    assert not any(c.url.path.endswith("/generate") for c in api.calls)
    first, last = steps[0], steps[-1]
    assert first[0] == app.PHASE_WORDS["planning"] and first[6]["interactive"] is False
    status, plan, task_id, question_id, question_box, _question, make_btn = last
    assert status == "The plan is ready."
    assert "How bees make honey" in plan and "$2.40" in plan and "120 credits" in plan
    assert task_id == "t1" and question_id is None
    assert question_box["visible"] is False
    assert make_btn["interactive"] is True and make_btn["value"] == "Make the video (spends $2.40)"


def test_the_make_button_stays_off_when_the_balance_is_short(fake) -> None:
    short = dict(PLAN_READY, quote=dict(QUOTE, sufficient=False))
    fake([short])
    last = list(app.plan_video("sk-test", "bees", 30, "vertical"))[-1]
    assert last[6]["interactive"] is False
    assert "does not cover" in last[1]


def test_a_question_is_shown_then_answered(fake) -> None:
    api = fake([NEEDS_INPUT, PLAN_READY])
    asked = list(app.plan_video("sk-test", "bees", 30, "vertical"))[-1]
    assert asked[3] == "q1" and asked[4]["visible"] is True and "Who is the video for?" in asked[5]

    planned = list(app.answer_question("sk-test", "t1", "q1", "Kids"))[-1]
    answer_call = next(c for c in api.calls if c.url.path.endswith("/answer"))
    assert json.loads(answer_call.content) == {"question_id": "q1", "answer": "Kids"}
    assert planned[0] == "The plan is ready."


def test_make_video_generates_and_shows_the_mp4(fake) -> None:
    api = fake([task("generating"), COMPLETED])
    steps = list(app.make_video("sk-test", "t1"))
    assert api.calls[0].url.path == "/api/v1/public/videos/t1/generate"
    status, video, link, _btn = steps[-1]
    assert status == "Your video is ready."
    assert video == "https://cdn.test/v.mp4"
    assert "https://studio.zebracat.ai/storyboard/42" in link


def test_a_bad_key_gets_a_plain_error(fake) -> None:
    fake([], key="sk-wrong")
    with pytest.raises(gr.Error, match="did not accept this API key"):
        list(app.plan_video("sk-wrong", "bees", 30, "vertical"))


def test_no_key_and_no_brief_are_refused_before_any_call() -> None:
    with pytest.raises(gr.Error, match="Paste your Zebracat API key"):
        list(app.plan_video("", "bees", 30, "vertical"))
    with pytest.raises(gr.Error, match="Write what the video should be about"):
        list(app.plan_video("sk-test", "  ", 30, "vertical"))


def test_follow_stops_at_the_deadline() -> None:
    api = FakeAPI([task("generating")] * 5)
    now = [0.0]

    def sleep(seconds: float) -> None:
        now[0] += seconds

    views = list(app.follow(api.client(), "t1", timeout_s=10, sleep=sleep, clock=lambda: now[0]))
    assert len(views) == 3  # reads at 0 s, 5 s and 10 s


def test_the_page_builds_and_holds_no_key() -> None:
    demo = app.build()
    boxes = [c["props"] for c in demo.config["components"] if c.get("props", {}).get("type") == "password"]
    assert len(boxes) == 1 and not boxes[0].get("value")
    assert app.SITE.startswith("https://www.zebracat.ai/?utm_source=huggingface")
