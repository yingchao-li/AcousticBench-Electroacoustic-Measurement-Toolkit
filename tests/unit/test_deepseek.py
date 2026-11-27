"""Tests for the DeepSeek client (:mod:`acousticbench.ai.deepseek`).

All HTTP calls are mocked; no test requires network access or a real API key.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from acousticbench.ai import deepseek as ds
from acousticbench.ai.deepseek import (
    DEFAULT_MODEL,
    DeepSeekError,
    DeepSeekSettings,
    chat_completion,
    load_settings,
    parse_dotenv,
    resolve_api_key,
)


class _FakeResponse:
    """Minimal stand-in for :class:`requests.Response`."""

    def __init__(self, status_code: int, payload: Any, *, text: str | None = None) -> None:
        self.status_code = status_code
        self._payload = payload
        if text is not None:
            self.text = text
        elif isinstance(payload, Exception):
            self.text = "not json"
        else:
            self.text = json.dumps(payload)

    def json(self) -> Any:
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def _settings(**overrides: Any) -> DeepSeekSettings:
    defaults: dict[str, Any] = {
        "api_key": "sk-test-key",
        "base_url": "https://example.invalid",
        "model": "test-model",
        "timeout_s": 1.0,
        "max_tokens": 128,
    }
    defaults.update(overrides)
    return DeepSeekSettings(**defaults)


def _success_payload(content: str = "解释文本", **usage: int) -> dict[str, Any]:
    return {
        "model": "test-model",
        "choices": [
            {"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}
        ],
        "usage": {
            "prompt_tokens": usage.get("prompt", 10),
            "completion_tokens": usage.get("completion", 20),
            "completion_tokens_details": {"reasoning_tokens": usage.get("reasoning", 5)},
        },
    }


# ---------------------------------------------------------------------------
# Configuration resolution
# ---------------------------------------------------------------------------
def test_parse_dotenv(tmp_path: Path) -> None:
    path = tmp_path / ".env"
    path.write_text(
        "# comment\n"
        "\n"
        "DEEPSEEK_API_KEY='sk-quoted'\n"
        'DEEPSEEK_MODEL="deepseek-flash"\n'
        "export DEEPSEEK_TIMEOUT_S=12\n"
        "MALFORMED_LINE\n"
        "EMPTY=\n",
        encoding="utf-8",
    )
    parsed = parse_dotenv(path)
    assert parsed["DEEPSEEK_API_KEY"] == "sk-quoted"
    assert parsed["DEEPSEEK_MODEL"] == "deepseek-flash"
    assert parsed["DEEPSEEK_TIMEOUT_S"] == "12"
    assert parsed["EMPTY"] == ""
    assert "MALFORMED_LINE" not in parsed


def test_parse_dotenv_missing_file(tmp_path: Path) -> None:
    assert parse_dotenv(tmp_path / "absent.env") == {}


def test_resolve_api_key_prefers_environment(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / ".env").write_text("DEEPSEEK_API_KEY=sk-from-file\n", encoding="utf-8")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-from-env")
    assert resolve_api_key(tmp_path) == ("sk-from-env", "env")


def test_resolve_api_key_from_dotenv(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    (tmp_path / ".env").write_text("DEEPSEEK_API_KEY=sk-from-file\n", encoding="utf-8")
    assert resolve_api_key(tmp_path) == ("sk-from-file", ".env")


def test_resolve_api_key_from_legacy_api_file(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    (tmp_path / "api.py").write_text(
        '# scratch file\ndeeepseek_api = "sk-legacy12345678"\n', encoding="utf-8"
    )
    assert resolve_api_key(tmp_path) == ("sk-legacy12345678", "api.py")


def test_resolve_api_key_unconfigured(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    assert resolve_api_key(tmp_path) == (None, "unconfigured")


def test_load_settings_reads_env_and_dotenv(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-v4-pro")
    (tmp_path / ".env").write_text(
        "DEEPSEEK_API_KEY=sk-file\nDEEPSEEK_TIMEOUT_S=33\n", encoding="utf-8"
    )
    settings = load_settings(tmp_path)
    assert settings.configured is True
    assert settings.api_key == "sk-file"
    assert settings.model == "deepseek-v4-pro"
    assert settings.timeout_s == 33.0
    assert settings.source == ".env"


def test_settings_describe_hides_secret(tmp_path: Path) -> None:
    settings = _settings()
    described = settings.describe()
    assert "api_key" not in described
    assert "sk-test-key" not in json.dumps(described)
    assert described["configured"] is True
    assert described["model"] == "test-model"


def test_default_model_is_flash() -> None:
    assert DEFAULT_MODEL == "deepseek-flash"


# ---------------------------------------------------------------------------
# Chat completion
# ---------------------------------------------------------------------------
def test_chat_completion_success(monkeypatch, tmp_path: Path) -> None:
    captured: dict[str, Any] = {}

    def fake_post(url, headers=None, json=None, timeout=None):  # noqa: A002 - requests API
        captured.update(url=url, headers=headers, payload=json, timeout=timeout)
        return _FakeResponse(
            200, _success_payload("这是一段解释", prompt=11, completion=22, reasoning=7)
        )

    monkeypatch.setattr(ds.requests, "post", fake_post)
    reply = chat_completion(
        [{"role": "user", "content": "解释本页"}], settings=_settings()
    )
    assert reply.content == "这是一段解释"
    assert reply.model == "test-model"
    assert reply.prompt_tokens == 11
    assert reply.completion_tokens == 22
    assert reply.reasoning_tokens == 7
    assert captured["url"] == "https://example.invalid/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer sk-test-key"
    assert captured["payload"]["model"] == "test-model"
    assert captured["payload"]["stream"] is False
    assert captured["payload"]["max_tokens"] == 128


def test_chat_completion_requires_key(tmp_path: Path) -> None:
    with pytest.raises(DeepSeekError, match="No DeepSeek API key"):
        chat_completion(
            [{"role": "user", "content": "x"}],
            settings=DeepSeekSettings(api_key=None),
        )


def test_chat_completion_rejects_empty_messages() -> None:
    with pytest.raises(DeepSeekError, match="empty"):
        chat_completion([], settings=_settings())


def test_chat_completion_rejects_unknown_role() -> None:
    with pytest.raises(DeepSeekError, match="role"):
        chat_completion(
            [{"role": "system", "content": "s"}, {"role": "tool", "content": "x"}],
            settings=_settings(),
        )


def test_chat_completion_http_error(monkeypatch) -> None:
    def fake_post(url, headers=None, json=None, timeout=None):  # noqa: A002
        return _FakeResponse(401, {"error": {"message": "Authentication Fails"}})

    monkeypatch.setattr(ds.requests, "post", fake_post)
    with pytest.raises(DeepSeekError, match="HTTP 401"):
        chat_completion([{"role": "user", "content": "x"}], settings=_settings())


def test_chat_completion_retries_server_errors_then_succeeds(monkeypatch) -> None:
    calls = {"n": 0}
    sleeps: list[float] = []

    def fake_post(url, headers=None, json=None, timeout=None):  # noqa: A002
        calls["n"] += 1
        if calls["n"] == 1:
            return _FakeResponse(503, {"error": {"message": "overloaded"}})
        return _FakeResponse(200, _success_payload("ok"))

    monkeypatch.setattr(ds.requests, "post", fake_post)
    monkeypatch.setattr(ds.time, "sleep", lambda seconds: sleeps.append(seconds))
    reply = chat_completion(
        [{"role": "user", "content": "x"}], settings=_settings(), retries=1
    )
    assert reply.content == "ok"
    assert calls["n"] == 2
    assert sleeps == [1.5]


def test_chat_completion_network_error(monkeypatch) -> None:
    def fake_post(url, headers=None, json=None, timeout=None):  # noqa: A002
        raise ds.requests.RequestException("connection reset")

    monkeypatch.setattr(ds.requests, "post", fake_post)
    monkeypatch.setattr(ds.time, "sleep", lambda seconds: None)
    with pytest.raises(DeepSeekError, match="Network error"):
        chat_completion(
            [{"role": "user", "content": "x"}], settings=_settings(), retries=0
        )


def test_chat_completion_empty_content_is_an_error(monkeypatch) -> None:
    def fake_post(url, headers=None, json=None, timeout=None):  # noqa: A002
        return _FakeResponse(200, _success_payload(content=""))

    monkeypatch.setattr(ds.requests, "post", fake_post)
    with pytest.raises(DeepSeekError, match="empty"):
        chat_completion([{"role": "user", "content": "x"}], settings=_settings())


def test_chat_completion_invalid_json(monkeypatch) -> None:
    def fake_post(url, headers=None, json=None, timeout=None):  # noqa: A002
        return _FakeResponse(200, ValueError("not json"))

    monkeypatch.setattr(ds.requests, "post", fake_post)
    with pytest.raises(DeepSeekError, match="invalid JSON"):
        chat_completion([{"role": "user", "content": "x"}], settings=_settings())
