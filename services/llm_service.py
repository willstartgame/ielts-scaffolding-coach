"""Unified LLM gateway with provider switching, 429 retry/fallback, and token logging."""

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
import logging
import os
import time
from typing import Any

from dotenv import load_dotenv
import httpx

from services.grammar_service import _apply_dummy_corrections

logger = logging.getLogger(__name__)


class LLMServiceError(RuntimeError):
    """Base error raised by LLM providers or gateway calls."""


class LLMRateLimitError(LLMServiceError):
    """Raised when an LLM provider rejects a request with HTTP 429 / quota exhaustion."""


class LLMConfigurationError(LLMServiceError):
    """Raised when a required API key or provider configuration is missing."""


@dataclass(frozen=True)
class LLMUsage:
    """Normalized token usage metrics across LLM providers."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    def as_dict(self) -> dict[str, int]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
        }


@dataclass(frozen=True)
class LLMResponse:
    """Normalized generation response returned by LLMGateway."""

    text: str
    provider: str
    model: str
    latency_ms: float
    usage: LLMUsage = field(default_factory=LLMUsage)
    used_fallback: bool = False
    retries: int = 0


@dataclass(frozen=True)
class LLMSettings:
    """Environment-driven settings for primary/fallback LLM providers and safety caps."""

    provider: str = "mock"
    fallback_provider: str | None = None
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-6-luna"
    max_retries: int = 2
    retry_base_delay_sec: float = 1.0
    timeout_sec: float = 30.0

    @classmethod
    def from_env(cls) -> "LLMSettings":
        """Load .env safely (never overriding explicit env vars) and resolve settings."""
        load_dotenv(override=False)

        gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
        raw_provider = os.environ.get("LLM_PROVIDER", "").strip().lower()
        if raw_provider:
            provider = raw_provider
        else:
            provider = "gemini" if gemini_key else "mock"

        raw_fallback = os.environ.get("LLM_FALLBACK_PROVIDER", "").strip().lower()
        fallback_provider = raw_fallback or None

        max_retries = max(0, min(5, int(os.environ.get("LLM_MAX_RETRIES", "2"))))
        retry_base_delay = max(
            0.0, float(os.environ.get("LLM_RETRY_BASE_DELAY_SEC", "1.0"))
        )
        timeout_sec = max(1.0, float(os.environ.get("LLM_TIMEOUT_SEC", "30.0")))

        return cls(
            provider=provider,
            fallback_provider=fallback_provider,
            gemini_api_key=gemini_key,
            gemini_model=os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
            or "gemini-3.5-flash-lite",
            openai_api_key=os.environ.get("OPENAI_API_KEY", "").strip(),
            openai_base_url=(
                os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").strip()
                or "https://api.openai.com/v1"
            ),
            openai_model=os.environ.get("OPENAI_MODEL", "gpt-6-luna").strip()
            or "gpt-6-luna",
            max_retries=max_retries,
            retry_base_delay_sec=retry_base_delay,
            timeout_sec=timeout_sec,
        )


class BaseLLMProvider(ABC):
    """Abstract interface for LLM provider backends."""

    provider_name: str
    model_name: str

    @abstractmethod
    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.2,
        max_output_tokens: int = 1024,
    ) -> LLMResponse:
        """Generate a text completion for the given system and user prompts."""


class MockLLMProvider(BaseLLMProvider):
    """Offline mock provider using deterministic rules for zero-cost testing."""

    def __init__(self, model_name: str = "mock-gec-v1") -> None:
        self.provider_name = "mock"
        self.model_name = model_name

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.2,
        max_output_tokens: int = 1024,
    ) -> LLMResponse:
        _ = (temperature, max_output_tokens)
        t0 = time.perf_counter()
        output_text = _apply_dummy_corrections(user_prompt)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        prompt_tokens = len(system_prompt.split()) + len(user_prompt.split())
        completion_tokens = len(output_text.split())
        usage = LLMUsage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
        )
        return LLMResponse(
            text=output_text,
            provider=self.provider_name,
            model=self.model_name,
            latency_ms=latency_ms,
            usage=usage,
        )


class GeminiLLMProvider(BaseLLMProvider):
    """Google Gemini API provider powered by the official google-genai SDK."""

    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-3.5-flash-lite",
        client: Any | None = None,
    ) -> None:
        self.provider_name = "gemini"
        self.model_name = model_name
        if client is not None:
            self._client = client
        else:
            if not api_key:
                raise LLMConfigurationError(
                    "GEMINI_API_KEY is missing. Set it in .env or use LLM_PROVIDER=mock."
                )
            from google import genai

            self._client = genai.Client(api_key=api_key)

    @staticmethod
    def _is_rate_limit_error(exc: Exception) -> bool:
        code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        if code == 429:
            return True
        message = str(exc).lower()
        return (
            "429" in message
            or "resource_exhausted" in message
            or "rate limit" in message
            or "quota" in message
        )

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.2,
        max_output_tokens: int = 1024,
    ) -> LLMResponse:
        from google.genai import types

        t0 = time.perf_counter()
        try:
            config = types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )
            response = self._client.models.generate_content(
                model=self.model_name,
                contents=user_prompt,
                config=config,
            )
        except Exception as exc:
            if self._is_rate_limit_error(exc):
                raise LLMRateLimitError(f"Gemini rate limit exceeded: {exc}") from exc
            raise LLMServiceError(f"Gemini request failed: {exc}") from exc

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        usage_meta = getattr(response, "usage_metadata", None)
        prompt_tokens = int(getattr(usage_meta, "prompt_token_count", 0) or 0)
        completion_tokens = int(getattr(usage_meta, "candidates_token_count", 0) or 0)
        total_tokens = int(
            getattr(usage_meta, "total_token_count", 0)
            or (prompt_tokens + completion_tokens)
        )
        return LLMResponse(
            text=(getattr(response, "text", None) or "").strip(),
            provider=self.provider_name,
            model=self.model_name,
            latency_ms=latency_ms,
            usage=LLMUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
            ),
        )


class OpenAICompatibleLLMProvider(BaseLLMProvider):
    """OpenAI-compatible REST provider (for GPT-6 Luna, OpenAI, or local gateways)."""

    def __init__(
        self,
        api_key: str,
        model_name: str = "gpt-6-luna",
        base_url: str = "https://api.openai.com/v1",
        timeout_sec: float = 30.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.provider_name = "openai_compatible"
        self.model_name = model_name
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout_sec = timeout_sec
        self._http_client = http_client

        if self._http_client is None and not self._api_key:
            raise LLMConfigurationError(
                "OPENAI_API_KEY is missing for openai_compatible provider."
            )

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.2,
        max_output_tokens: int = 1024,
    ) -> LLMResponse:
        url = f"{self._base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_output_tokens,
        }

        t0 = time.perf_counter()
        owns_client = self._http_client is None
        client = self._http_client or httpx.Client(timeout=self._timeout_sec)
        try:
            response = client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise LLMServiceError(f"OpenAI-compatible transport error: {exc}") from exc
        finally:
            if owns_client:
                client.close()

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if response.status_code == 429:
            raise LLMRateLimitError(
                f"OpenAI-compatible rate limit exceeded (HTTP 429): {response.text[:200]}"
            )
        if response.status_code >= 400:
            raise LLMServiceError(
                f"OpenAI-compatible HTTP {response.status_code}: {response.text[:200]}"
            )

        data = response.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMServiceError(
                f"Unexpected OpenAI-compatible response payload: {data}"
            ) from exc

        usage_data = data.get("usage") or {}
        prompt_tokens = int(usage_data.get("prompt_tokens", 0) or 0)
        completion_tokens = int(usage_data.get("completion_tokens", 0) or 0)
        total_tokens = int(
            usage_data.get("total_tokens", 0) or (prompt_tokens + completion_tokens)
        )
        return LLMResponse(
            text=(content or "").strip(),
            provider=self.provider_name,
            model=self.model_name,
            latency_ms=latency_ms,
            usage=LLMUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
            ),
        )


class LLMGateway:
    """Unified gateway handling 429 retries, fallback provider routing, and telemetry."""

    def __init__(
        self,
        primary: BaseLLMProvider,
        fallback: BaseLLMProvider | None = None,
        *,
        max_retries: int = 2,
        retry_base_delay_sec: float = 1.0,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.primary = primary
        self.fallback = fallback
        self.max_retries = max(0, max_retries)
        self.retry_base_delay_sec = max(0.0, retry_base_delay_sec)
        self._sleep_fn = sleep_fn

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.2,
        max_output_tokens: int = 1024,
    ) -> LLMResponse:
        retries_used = 0
        last_error: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response = self.primary.generate(
                    system_prompt,
                    user_prompt,
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                )
                result = LLMResponse(
                    text=response.text,
                    provider=response.provider,
                    model=response.model,
                    latency_ms=response.latency_ms,
                    usage=response.usage,
                    used_fallback=False,
                    retries=retries_used,
                )
                self._log_call(result)
                return result
            except LLMRateLimitError as exc:
                last_error = exc
                if attempt < self.max_retries:
                    delay = self.retry_base_delay_sec * (2**attempt)
                    retries_used += 1
                    logger.warning(
                        "LLM rate limit on %s (%s), retrying in %.2fs (%d/%d)",
                        self.primary.provider_name,
                        self.primary.model_name,
                        delay,
                        attempt + 1,
                        self.max_retries,
                    )
                    if delay > 0:
                        self._sleep_fn(delay)
                    continue
                break
            except LLMServiceError as exc:
                last_error = exc
                break

        if self.fallback is not None:
            logger.warning(
                "Falling back from %s to %s after error: %s",
                self.primary.provider_name,
                self.fallback.provider_name,
                last_error,
            )
            fb_response = self.fallback.generate(
                system_prompt,
                user_prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )
            result = LLMResponse(
                text=fb_response.text,
                provider=fb_response.provider,
                model=fb_response.model,
                latency_ms=fb_response.latency_ms,
                usage=fb_response.usage,
                used_fallback=True,
                retries=retries_used,
            )
            self._log_call(result)
            return result

        assert last_error is not None
        raise last_error

    @staticmethod
    def _log_call(response: LLMResponse) -> None:
        logger.info(
            "LLM call: provider=%s model=%s latency_ms=%.2f prompt_tok=%d "
            "completion_tok=%d total_tok=%d retries=%d fallback=%s",
            response.provider,
            response.model,
            response.latency_ms,
            response.usage.prompt_tokens,
            response.usage.completion_tokens,
            response.usage.total_tokens,
            response.retries,
            response.used_fallback,
        )


def _build_provider(provider_name: str, settings: LLMSettings) -> BaseLLMProvider:
    if provider_name == "mock":
        return MockLLMProvider()
    if provider_name == "gemini":
        return GeminiLLMProvider(
            api_key=settings.gemini_api_key,
            model_name=settings.gemini_model,
        )
    if provider_name == "openai_compatible":
        return OpenAICompatibleLLMProvider(
            api_key=settings.openai_api_key,
            model_name=settings.openai_model,
            base_url=settings.openai_base_url,
            timeout_sec=settings.timeout_sec,
        )
    raise LLMConfigurationError(
        f"Unsupported LLM provider '{provider_name}'. "
        "Choose from: 'mock', 'gemini', 'openai_compatible'."
    )


def create_llm_gateway(settings: LLMSettings | None = None) -> LLMGateway:
    """Build an LLMGateway from explicit settings or current environment variables."""
    resolved = settings or LLMSettings.from_env()
    primary = _build_provider(resolved.provider, resolved)
    fallback = (
        _build_provider(resolved.fallback_provider, resolved)
        if resolved.fallback_provider
        and resolved.fallback_provider != resolved.provider
        else None
    )
    return LLMGateway(
        primary=primary,
        fallback=fallback,
        max_retries=resolved.max_retries,
        retry_base_delay_sec=resolved.retry_base_delay_sec,
    )


def get_llm_gateway() -> LLMGateway:
    """Return an LLMGateway configured from the current environment."""
    return create_llm_gateway()
