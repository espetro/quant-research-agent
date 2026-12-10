from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass

import requests


@dataclass
class LLMConfig:
    provider: str = "offline"
    model: str = "claude-haiku-4-5"
    timeout: int = 45


def extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            raise
        return json.loads(match.group(0))


class ChatProvider:
    def complete(self, system: str, user: str) -> str:
        raise NotImplementedError


class AnthropicProvider(ChatProvider):
    def __init__(self, model: str, timeout: int = 45):
        self.model = model
        self.timeout = timeout
        self.key = os.environ.get("ANTHROPIC_API_KEY")
        if not self.key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set")

    def complete(self, system: str, user: str) -> str:
        response = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": self.key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": self.model,
                "max_tokens": 3000,
                "temperature": 0.2,
                "system": system,
                "messages": [{"role": "user", "content": user}],
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        body = response.json()
        return "".join(part.get("text", "") for part in body.get("content", []))


class OpenAICompatibleProvider(ChatProvider):
    def __init__(self, model: str, base_url: str, key: str, timeout: int = 45):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.key = key
        self.timeout = timeout

    def complete(self, system: str, user: str) -> str:
        response = requests.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.key}", "content-type": "application/json"},
            json={
                "model": self.model,
                "temperature": 0.2,
                "max_tokens": 3000,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


class OpenRouterProvider(OpenAICompatibleProvider):
    def __init__(self, model: str, timeout: int = 45):
        key = os.environ.get("OPENROUTER_API_KEY") or os.environ.get("AI_API_KEY_PAID")
        if not key:
            raise RuntimeError("OPENROUTER_API_KEY or AI_API_KEY_PAID is not set")
        super().__init__(model, "https://openrouter.ai/api/v1", key, timeout)


class CauceProvider(OpenAICompatibleProvider):
    def __init__(self, model: str, timeout: int = 45):
        key = os.environ.get("CAUCE_AI_API_KEY")
        base_url = os.environ.get("CAUCE_AI_BASE_URL") or "https://openrouter.ai/api/v1"
        if not key:
            raise RuntimeError("CAUCE_AI_API_KEY is not set")
        super().__init__(
            model or os.environ.get("CAUCE_AI_MODEL") or "openrouter/free", base_url, key, timeout
        )


def make_provider(config: LLMConfig) -> ChatProvider | None:
    if config.provider == "anthropic":
        return AnthropicProvider(config.model, config.timeout)
    if config.provider == "openrouter":
        return OpenRouterProvider(config.model, config.timeout)
    if config.provider == "cauce":
        return CauceProvider(config.model, config.timeout)
    return None
