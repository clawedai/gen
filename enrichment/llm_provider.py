"""LLM Provider abstraction layer — configurable model backend."""
from __future__ import annotations
import os
from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """Base class for LLM inference providers."""

    @abstractmethod
    def complete(self, prompt: str, system: str = "") -> str:
        """Send a prompt to the LLM and return the response."""
        raise NotImplementedError


class AnthropicProvider(LLMProvider):
    """Anthropic Claude models."""

    def __init__(self, api_key: str = "", model: str = "claude-3-5-sonnet-latest"):
        import anthropic
        effective_key = api_key or os.getenv("FILTER_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN", "")
        self.client = anthropic.Anthropic(api_key=effective_key)
        self.model = model

    def complete(self, prompt: str, system: str = "") -> str:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=10000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
        # content may contain ThinkingBlock(s) before TextBlock(s) when thinking is enabled.
        # Find the first TextBlock and return its text.
        for block in response.content:
            if block.type == "text":
                return block.text
        return ""


class OpenAIProvider(LLMProvider):
    """OpenAI or OpenAI-compatible models (Groq, Together, OpenRouter)."""

    def __init__(
        self,
        api_key: str = "",
        model: str = "gpt-4o-mini",
        base_url: str = "https://api.openai.com/v1",
    ):
        from openai import OpenAI
        self.client = OpenAI(
            api_key=api_key or os.getenv("OPENAI_API_KEY"),
            base_url=base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        )
        self.model = model

    def complete(self, prompt: str, system: str = "") -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=10000,
        )
        return response.choices[0].message.content


class OllamaProvider(LLMProvider):
    """Local Ollama models (Llama, Mistral, Gemma)."""

    def __init__(
        self,
        model: str = "llama3.1:8b",
        base_url: str = "http://localhost:11434",
    ):
        from openai import OpenAI
        self.client = OpenAI(
            api_key="ollama",
            base_url=f"{base_url.rstrip('/')}/v1",
        )
        self.model = model

    def complete(self, prompt: str, system: str = "") -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=10000,
        )
        return response.choices[0].message.content


# ── Factory ──────────────────────────────────────────────────────────────────

def get_llm_provider() -> LLMProvider:
    """Create LLM provider from environment variables.
    Defaults to Ollama (local, no external API calls).
    Set FILTER_PROVIDER=anthropic|openai|ollama to override."""
    provider = os.getenv("FILTER_PROVIDER", "ollama").lower()
    if provider == "anthropic":
        return AnthropicProvider(
            api_key=os.getenv("FILTER_API_KEY", "") or os.getenv("ANTHROPIC_AUTH_TOKEN", ""),
            model=os.getenv("FILTER_MODEL", "claude-3-5-sonnet-latest"),
        )
    elif provider == "openai":
        return OpenAIProvider(
            api_key=os.getenv("OPENAI_API_KEY", ""),
            model=os.getenv("FILTER_MODEL", "gpt-4o-mini"),
            base_url=os.getenv("OPENAI_BASE_URL", ""),
        )
    else:  # ollama (default)
        return OllamaProvider(
            model=os.getenv("FILTER_MODEL", "llama3.1:8b"),
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        )
