"""Zebracat AI video generator, bring your own API key.

The visitor's key is used only for that visitor's requests in their browser session: it is never stored, logged or
shared, and the Space holds no key of its own.
"""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, Iterator, Optional

import gradio as gr
from zebracat import AuthenticationError, InsufficientFundsError, Zebracat, ZebracatError

UTM = "utm_source=huggingface&utm_medium=referral&utm_campaign=dev-listings"
SITE = f"https://www.zebracat.ai/?{UTM}"
API_PAGE = f"https://www.zebracat.ai/api?{UTM}"
KEYS_PAGE = "https://studio.zebracat.ai/developers"
DOCS = "https://docs.zebracat.ai"

PLAN_TIMEOUT_S = 15 * 60
MAKE_TIMEOUT_S = 30 * 60

PHASE_WORDS = {
    "planning": "Writing the plan: script, shots, voice and music.",
    "needs_input": "The plan has a question for you.",
    "plan_ready": "The plan is ready.",
    "generating": "Making the shots.",
    "rendering": "Rendering the MP4.",
    "completed": "Your video is ready.",
    "failed": "The video failed.",
    "cancelled": "The video was cancelled.",
}


def make_client(api_key: str) -> Zebracat:
    key = (api_key or "").strip()
    if not key:
        raise gr.Error(f"Paste your Zebracat API key first. You can create one at {KEYS_PAGE}.")
    return Zebracat(api_key=key, max_retries=2)


def explain(error: ZebracatError) -> str:
    """One sentence for the visitor: what happened and what to do next."""
    if isinstance(error, AuthenticationError):
        return f"Zebracat did not accept this API key. Check it, or create a new one at {KEYS_PAGE}."
    if isinstance(error, InsufficientFundsError):
        return f"Your API balance does not cover this video. Top it up at {KEYS_PAGE}, then press the button again."
    return f"Zebracat answered: {error}. Try again in a minute."


def price_line(quote: Optional[Dict[str, Any]]) -> str:
    if not quote:
        return "The price is not ready yet."
    parts = []
    if quote.get("usd") is not None:
        parts.append(f"${quote['usd']}")
    if quote.get("credits") is not None:
        parts.append(f"{quote['credits']:g} credits")
    line = "Price to make it: " + " · ".join(parts) if parts else "Price to make it: see your quote."
    if quote.get("sufficient") is False:
        line += f". Your balance does not cover it yet: top up at {KEYS_PAGE}."
    return line


def plan_markdown(view: Dict[str, Any]) -> str:
    summary = view.get("plan_summary") or {}
    lines = [f"### {summary.get('title') or 'Your video plan'}"]
    facts = []
    if summary.get("seconds"):
        facts.append(f"{summary['seconds']:g} seconds")
    if summary.get("media_type"):
        facts.append(str(summary["media_type"]).replace("_", " "))
    if summary.get("language"):
        facts.append(str(summary["language"]))
    if facts:
        lines.append(" · ".join(facts))
    lines.append("")
    lines.append(f"**{price_line(view.get('quote'))}**")
    if view.get("quote", {}).get("why"):
        lines.append(view["quote"]["why"])
    editor = view.get("editor_url") or (view.get("links") or {}).get("editor")
    if editor:
        lines.append("")
        lines.append(f"Open the full plan in the Zebracat editor: {editor}")
    return "\n".join(lines)


def follow(
    client: Zebracat,
    task_id: str,
    timeout_s: float,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> Iterator[Dict[str, Any]]:
    """Read the video until it needs the visitor or is done, waiting as long as the API's poll_after_s says."""
    deadline = clock() + timeout_s
    while True:
        view = dict(client.get_video(task_id))
        yield view
        wait = view.get("poll_after_s")
        if wait is None or clock() >= deadline:
            return
        sleep(min(max(float(wait), 2.0), 30.0))


def _status(view: Dict[str, Any]) -> str:
    phase = str(view.get("phase"))
    text = PHASE_WORDS.get(phase, f"Status: {phase}.")
    if phase in ("failed", "cancelled") and view.get("error"):
        error = view["error"]
        text += f" {error.get('message') or error.get('code')}" if isinstance(error, dict) else f" {error}"
    return text


def _question_text(view: Dict[str, Any]) -> str:
    question = view.get("question") or {}
    text = f"**{question.get('question', '')}**"
    if question.get("options"):
        text += "\n\nOptions: " + ", ".join(str(o) for o in question["options"])
    return text


def _plan_outputs(view: Dict[str, Any]):
    """status, plan, task_id, question_id, question box, question text, make button."""
    phase = view.get("phase")
    asking = phase == "needs_input"
    ready = phase == "plan_ready"
    quote = view.get("quote") or {}
    label = f"Make the video (spends ${quote['usd']})" if ready and quote.get("usd") else "Make the video"
    return (
        _status(view),
        plan_markdown(view) if ready else "",
        view.get("task_id"),
        (view.get("question") or {}).get("id") if asking else None,
        gr.update(visible=asking),
        _question_text(view) if asking else "",
        gr.update(interactive=ready and quote.get("sufficient") is not False, value=label),
    )


def plan_video(api_key: str, brief: str, seconds: float, aspect: str):
    if not (brief or "").strip():
        raise gr.Error("Write what the video should be about first.")
    client = make_client(api_key)
    try:
        created = client.create_video(
            brief=brief.strip(), auto_generate=False, options={"seconds": seconds, "aspect": aspect}
        )
        for view in follow(client, created["task_id"], PLAN_TIMEOUT_S):
            yield _plan_outputs(view)
    except ZebracatError as error:
        raise gr.Error(explain(error))


def answer_question(api_key: str, task_id: Optional[str], question_id: Optional[str], answer: str):
    if not task_id or not question_id:
        raise gr.Error("There is no question to answer. Plan a video first.")
    if not (answer or "").strip():
        raise gr.Error("Write your answer first.")
    client = make_client(api_key)
    try:
        client.answer_video_question(task_id, question_id=question_id, answer=answer.strip())
        for view in follow(client, task_id, PLAN_TIMEOUT_S):
            yield _plan_outputs(view)
    except ZebracatError as error:
        raise gr.Error(explain(error))


def make_video(api_key: str, task_id: Optional[str]):
    """status, video, link, make button."""
    if not task_id:
        raise gr.Error("Plan a video first.")
    client = make_client(api_key)
    try:
        client.generate_video(task_id)
        yield "Making your video. This usually takes a few minutes.", None, "", gr.update(interactive=False)
        for view in follow(client, task_id, MAKE_TIMEOUT_S):
            link = ""
            if view.get("phase") == "completed":
                editor = view.get("editor_url") or (view.get("links") or {}).get("editor")
                link = f"[Download the MP4]({view.get('video_url')})"
                if editor:
                    link += f" · [Edit it in Zebracat]({editor})"
            yield _status(view), view.get("video_url"), link, gr.update(interactive=False)
    except ZebracatError as error:
        raise gr.Error(explain(error))


INTRO = f"""
# Zebracat AI video generator

Turn an idea, a script or an article link into a short video with voiceover, captions and music, using
[Zebracat]({SITE})'s text to video API with **your own API key**. You see the plan and its exact price first;
nothing is spent until you press **Make the video**.

1. Create an API key at [studio.zebracat.ai/developers]({KEYS_PAGE}) and paste it below. API keys pay from your API balance.
2. Write your idea and press **Plan it**. Planning is free.
3. Check the plan and the price, then make the video.
"""

KEY_NOTE = (
    "Your key is sent only with your own requests in this browser session. The Space does not store or log it. "
    "You can delete the key at any time on the developers page."
)

FOOTER = f"""
---
Build this into your own app: [Zebracat AI video API]({API_PAGE}) · [Docs]({DOCS}) ·
[Python SDK](https://github.com/zebracatai/zebracat-python) · [Node SDK](https://github.com/zebracatai/zebracat-node) ·
[LangChain](https://github.com/zebracatai/langchain-zebracat) · [CrewAI](https://github.com/zebracatai/crewai-zebracat) ·
[Vercel AI SDK](https://github.com/zebracatai/zebracat-ai-sdk) · MCP server for Claude and Cursor: `https://mcp.zebracat.ai/mcp`.
Source of this Space: [github.com/zebracatai/zebracat-hf-space](https://github.com/zebracatai/zebracat-hf-space).
"""


def build() -> gr.Blocks:
    with gr.Blocks(title="Zebracat AI video generator: text to video with your API key") as demo:
        task_id = gr.State(None)
        question_id = gr.State(None)

        gr.Markdown(INTRO)
        api_key = gr.Textbox(label="Zebracat API key", type="password", placeholder="sk-...", info=KEY_NOTE)
        brief = gr.Textbox(
            label="What is the video about?",
            lines=4,
            placeholder="An idea (\"How bees make honey\"), your own script, or a link to a blog post.",
        )
        with gr.Row():
            seconds = gr.Slider(15, 90, value=30, step=5, label="Length (seconds)")
            aspect = gr.Radio(
                ["vertical", "horizontal", "square"],
                value="vertical",
                label="Format",
                info="vertical for TikTok, Reels and Shorts; horizontal for YouTube",
            )
        plan_btn = gr.Button("Plan it (free)", variant="primary")

        status = gr.Markdown()
        with gr.Group(visible=False) as question_box:
            question_md = gr.Markdown()
            answer = gr.Textbox(label="Your answer")
            answer_btn = gr.Button("Send answer")
        plan_md = gr.Markdown()
        make_btn = gr.Button("Make the video", variant="primary", interactive=False)
        video = gr.Video(label="Your video", interactive=False)
        link = gr.Markdown()
        gr.Markdown(FOOTER)

        plan_outputs = [status, plan_md, task_id, question_id, question_box, question_md, make_btn]
        plan_btn.click(plan_video, [api_key, brief, seconds, aspect], plan_outputs)
        answer_btn.click(answer_question, [api_key, task_id, question_id, answer], plan_outputs)
        make_btn.click(make_video, [api_key, task_id], [status, video, link, make_btn])
    return demo


if __name__ == "__main__":
    build().queue(default_concurrency_limit=20).launch()
