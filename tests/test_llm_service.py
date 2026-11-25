"""Unit tests for the unified LLM gateway, retry/fallback logic, and adapters."""

import json
from types import SimpleNamespace

import httpx
import pytest

from services.llm_service import (
    BaseLLMProvider,
    GeminiLLMProvider,
    LLMGateway,
    LLMRateLimitError,
    LLMResponse,
    LLMServiceError,
    LLMSettings,
    LLMUsage,
    MockLLMProvider,
    OpenAICompatibleLLMProvider,
)


class _FlakyRateLimitProvider(BaseLLMProvider):
    """Fake provider failing with 429 for a configured number of calls."""

    def __init__(self, fail_times: int, response_text: str = "He goes home.") -> None:
        self.provider_name = "flaky"
        self.model_name = "flaky-model"
        self.fail_times = fail_times
        self.calls = 0
        self.response_text = response_text

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.2,
        max_output_tokens: int = 1024,
    ) -> LLMResponse:
        _ = (system_prompt, user_prompt, temperature, max_output_tokens)
        self.calls += 1
        if self.calls <= self.fail_times:
            raise LLMRateLimitError("HTTP 429 simulated")
        return LLMResponse(
            text=self.response_text,
            provider=self.provider_name,
            model=self.model_name,
            latency_ms=12.5,
            usage=LLMUsage(prompt_tokens=10, completion_tokens=4, total_tokens=14),
        )


def test_mock_provider_generates_correction_and_usage():
    provider = MockLLMProvider()
    res = provider.generate("sys", "Although he go to school, but there is many student.")
    assert res.provider == "mock"
    assert "goes" in res.text
    assert "but" not in res.text
    assert res.usage.total_tokens > 0


def test_gateway_retries_429_with_exponential_backoff():
    primary = _FlakyRateLimitProvider(fail_times=2, response_text="Fixed sentence.")
    sleep_calls: list[float] = []
    gateway = LLMGateway(
        primary=primary,
        max_retries=2,
        retry_base_delay_sec=0.5,
        sleep_fn=sleep_calls.append,
    )

    res = gateway.generate("sys", "draft")
    assert res.text == "Fixed sentence."
    assert res.retries == 2
    assert res.used_fallback is False
    assert sleep_calls == [0.5, 1.0]


def test_gateway_falls_back_after_exhausted_429_retries():
    primary = _FlakyRateLimitProvider(fail_times=5)
    fallback = MockLLMProvider(model_name="fallback-mock")
    sleep_calls: list[float] = []
    gateway = LLMGateway(
        primary=primary,
        fallback=fallback,
        max_retries=1,
        retry_base_delay_sec=0.25,
        sleep_fn=sleep_calls.append,
    )

    res = gateway.generate("sys", "He go home.")
    assert res.provider == "mock"
    assert res.model == "fallback-mock"
    assert res.used_fallback is True
    assert res.retries == 1
    assert sleep_calls == [0.25]
    assert "goes" in res.text


def test_gateway_raises_when_no_fallback_configured():
    primary = _FlakyRateLimitProvider(fail_times=3)
    gateway = LLMGateway(
        primary=primary,
        fallback=None,
        max_retries=1,
        retry_base_delay_sec=0.0,
    )
    with pytest.raises(LLMRateLimitError):
        gateway.generate("sys", "draft")


def test_openai_compatible_provider_parses_response_and_429():
    def handler_ok(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        assert body["model"] == "gpt-6-luna"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "He goes to school."}}],
                "usage": {
                    "prompt_tokens": 15,
                    "completion_tokens": 5,
                    "total_tokens": 20,
                },
            },
        )

    client_ok = httpx.Client(transport=httpx.MockTransport(handler_ok))
    provider_ok = OpenAICompatibleLLMProvider(
        api_key="test-key",
        model_name="gpt-6-luna",
        http_client=client_ok,
    )
    res = provider_ok.generate("sys", "He go to school.")
    assert res.text == "He goes to school."
    assert res.usage.total_tokens == 20

    client_429 = httpx.Client(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(429, text="rate limit")
        )
    )
    provider_429 = OpenAICompatibleLLMProvider(
        api_key="test-key",
        http_client=client_429,
    )
    with pytest.raises(LLMRateLimitError):
        provider_429.generate("sys", "He go to school.")


def test_gemini_provider_parses_usage_and_maps_rate_limit():
    class _FakeModels:
        def __init__(self, should_fail: bool = False) -> None:
            self.should_fail = should_fail

        def generate_content(self, **kwargs):
            _ = kwargs
            if self.should_fail:
                raise RuntimeError("429 RESOURCE_EXHAUSTED: Quota exceeded")
            return SimpleNamespace(
                text="He goes to school.",
                usage_metadata=SimpleNamespace(
                    prompt_token_count=12,
                    candidates_token_count=5,
                    total_token_count=17,
                ),
            )

    fake_client = SimpleNamespace(models=_FakeModels())
    provider = GeminiLLMProvider(api_key="dummy", client=fake_client)
    res = provider.generate("sys", "He go to school.")
    assert res.provider == "gemini"
    assert res.text == "He goes to school."
    assert res.usage.prompt_tokens == 12
    assert res.usage.completion_tokens == 5
    assert res.usage.total_tokens == 17

    failing_client = SimpleNamespace(models=_FakeModels(should_fail=True))
    failing_provider = GeminiLLMProvider(api_key="dummy", client=failing_client)
    with pytest.raises(LLMRateLimitError):
        failing_provider.generate("sys", "He go to school.")


def test_settings_from_env_respects_provider_override(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    settings = LLMSettings.from_env()
    assert settings.provider == "mock"

    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key-for-settings-test")
    settings_auto = LLMSettings.from_env()
    assert settings_auto.provider == "gemini"
