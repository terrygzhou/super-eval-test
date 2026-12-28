"""Shared defaults and constants."""

from __future__ import annotations

# LLM endpoint — LiteLLM proxy (host port 4001 -> container 4000).
# All LLM calls (test-data generation, LLM judge, OpenHands agent) go through
# it as an OpenAI-compatible /v1/chat/completions endpoint, authenticated with
# the `super-test` virtual key (created in LiteLLM on 2026-12-28; models:
# muse-glimmer-1.5-30b, gemini-4-hydrogen). Override via --llm-url /
# --llm-model / config.yaml `llm:` block. From inside Docker use
# http://host.docker.internal:4001 instead of localhost.
DEFAULT_LLM_BASE_URL: str = "http://localhost:4001"
DEFAULT_LLM_MODEL: str = "muse-glimmer-1.5-30b"
DEFAULT_LLM_API_KEY: str = "sk-3bYdxBVRlcbHu4ZnaBVoZA"  # LiteLLM virtual key alias: super-test
# OpenHands talks to the same LiteLLM proxy; model name is the LiteLLM
# model_name (no provider prefix).
DEFAULT_OPENHANDS_LLM_MODEL: str = "muse-glimmer-1.5-30b"

