---
title: Zebracat AI Video Generator
emoji: 🎬
colorFrom: indigo
colorTo: pink
sdk: gradio
sdk_version: 6.33.1
app_file: app.py
pinned: true
license: mit
short_description: Text to video with your own Zebracat API key
tags:
  - text-to-video
  - video-generation
  - ai-video
  - api
---

# Zebracat AI video generator: text to video with your own API key

This app turns an idea, a script or an article link into a short video with voiceover, captions and music, using the [Zebracat](https://www.zebracat.ai/?utm_source=huggingface&utm_medium=referral&utm_campaign=dev-listings) AI video generator API. You bring your own API key: the app plans the video, shows you the plan and its exact price, and makes it only when you press **Make the video**, on your own API balance.

Run it on your own machine:

```sh
pip install -r requirements.txt
python app.py
```

1. Create an API key at [studio.zebracat.ai/developers](https://studio.zebracat.ai/developers).
2. Paste it, write your idea, pick a length and a format (vertical for TikTok, Reels and Shorts; horizontal for YouTube) and press **Plan it**. Planning is free.
3. Check the plan and the price, then make the video. You get the MP4 and a link to edit it in Zebracat.

## Sign in

The app takes an API key only: a shared page has many visitors, and it must not hold anyone's account sign-in. The key spends your API dollar balance, not your plan's credits.

The key goes only into your own requests, in your browser session. The app has no key of its own and does not store or log yours. You can delete the key on the developers page at any time.

## Build it into your own app

- [Zebracat AI video API](https://www.zebracat.ai/api?utm_source=huggingface&utm_medium=referral&utm_campaign=dev-listings) and [docs](https://docs.zebracat.ai)
- SDKs: [Python](https://github.com/zebracatai/zebracat-python) (`pip install zebracat`), [Node](https://github.com/zebracatai/zebracat-node) (`npm install @zebracat/sdk`)
- Agent tools: [LangChain](https://github.com/zebracatai/langchain-zebracat), [CrewAI](https://github.com/zebracatai/crewai-zebracat), [Vercel AI SDK](https://github.com/zebracatai/zebracat-ai-sdk)
- MCP server for Claude, Cursor and other agents: `https://mcp.zebracat.ai/mcp`

## What is on Hugging Face

The hosted Space is the static page in [`static/`](static/). The Gradio app in this folder runs on your own machine.

## Run it locally

```bash
pip install -r requirements-dev.txt
python app.py
pytest -q
```

The tests run against a fake API: no key, no network, nothing spent.

The source is at [github.com/zebracatai/zebracat-hf-space](https://github.com/zebracatai/zebracat-hf-space). MIT licence.
