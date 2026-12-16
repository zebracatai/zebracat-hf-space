"""A fake Zebracat API on httpx.MockTransport: real request and answer shapes, no network, nothing spent."""

from __future__ import annotations

import json
from typing import Any, Dict, List

import httpx
from zebracat import Zebracat

BASE = "https://api.test"
PREFIX = "/api/v1/public"

QUOTE = {
    "pool": "api_dollar",
    "credits": 120,
    "credit_part": "video",
    "usd": "2.40",
    "basis": "plan",
    "breakdown": [],
    "available": 10.0,
    "sufficient": True,
    "why": "12 AI video shots at 10 credits each.",
}


def task(phase: str, **extra: Any) -> Dict[str, Any]:
    view: Dict[str, Any] = {
        "task_id": "t1",
        "status": "processing",
        "phase": phase,
        "project_id": 42,
        "run_id": "r1",
        "links": {"self": "", "plan": "", "quote": "", "editor": "https://studio.zebracat.ai/storyboard/42"},
        "poll_after_s": 5,
        "next_step": None,
        "engine": "v2",
        "video_type": "ai_video",
        "created_at": None,
        "updated_at": None,
    }
    view.update(extra)
    return view


class FakeAPI:
    """Answers the calls the tools make. ``reads`` is the phases ``GET /videos/{id}`` answers in turn."""

    def __init__(self, reads: List[Dict[str, Any]]) -> None:
        self.reads = list(reads)
        self.calls: List[httpx.Request] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        path = request.url.path.removeprefix(PREFIX)
        if request.headers.get("x-api-key") != "sk-test":
            return httpx.Response(401, json={"error": "Invalid API key.", "code": "authentication_failed", "type": "authentication"})
        if request.method == "POST" and path == "/videos":
            return httpx.Response(202, json=task("planning"))
        if request.method == "POST" and path == "/videos/t1/answer":
            return httpx.Response(200, json=task("planning"))
        if request.method == "POST" and path == "/videos/t1/generate":
            return httpx.Response(202, json=task("generating"))
        if request.method == "GET" and path == "/videos/t1":
            return httpx.Response(200, json=self.reads.pop(0))
        return httpx.Response(404, json={"error": "not found", "code": "not_found", "type": "not_found"})

    def client(self, api_key: str = "sk-test") -> Zebracat:
        client = Zebracat(
            api_key=api_key,
            base_url=BASE,
            max_retries=0,
            http_client=httpx.Client(transport=httpx.MockTransport(self.handler), base_url=BASE),
        )
        client._sleep = lambda _seconds: None
        return client

    def body(self, index: int) -> Dict[str, Any]:
        return json.loads(self.calls[index].content)


PLAN_READY = task(
    "plan_ready",
    poll_after_s=None,
    plan_summary={"rev": 3, "title": "How bees make honey", "media_type": "ai_video", "audio_mode": "narration", "seconds": 30},
    quote=QUOTE,
)
NEEDS_INPUT = task(
    "needs_input",
    poll_after_s=None,
    question={"id": "q1", "question": "Who is the video for?", "options": ["Kids", "Adults"], "allowCustom": True},
)
COMPLETED = task("completed", poll_after_s=None, status="completed", video_url="https://cdn.test/v.mp4")
FAILED = task("failed", poll_after_s=None, status="failed", error={"code": "engine", "message": "A shot could not be made."})
