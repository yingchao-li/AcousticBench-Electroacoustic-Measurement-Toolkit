"""Minimal DeepSeek chat-completion client.

The client talks to the OpenAI-compatible DeepSeek endpoint
(``POST {base_url}/chat/completions``) using :mod:`requests`.  It intentionally
does **not** depend on the ``openai`` package so the core toolkit keeps a small
dependency set.

Configuration
-------------
The API key and endpoint are resolved in this order (first hit wins):

1. environment variables ``DEEPSEEK_API_KEY``, ``DEEPSEEK_BASE_URL``,
   ``DEEPSEEK_MODEL`` (and ``DEEPSEEK_TIMEOUT_S``);
2. a repository-root ``.env`` file with the same keys
   (``KEY=VALUE`` lines, ``#`` comments, optional quotes);
3. the legacy repository-root ``api.py`` placeholder, which is parsed for a
   ``sk-...`` token (kept for backwards compatibility only; ``.env`` is the
   supported location and ``api.py`` is ignored by git).

Never commit the key.  ``.env`` is listed in ``.gitignore``.

Example
-------
>>> from acousticbench.ai import chat_completion, load_settings
>>> settings = load_settings()
>>> settings.configured  # doctest: +SKIP
True
>>> reply = chat_completion(  # doctest: +SKIP
...     [{"role": "user", "content": "Explain what an insertion gain of 6 dB means."}],
...     settings=settings,
... )
>>> reply.content  # doctest: +SKIP
'...'
"""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import requests

from acousticbench.config import repo_root
from acousticbench.exceptions import AcousticBenchError

__all__ = [
    "DEFAULT_BASE_URL",
    "DEFAULT_MODEL",
    "DeepSeekError",
    "DeepSeekReply",
    "DeepSeekSettings",
    "chat_completion",
    "load_settings",
    "parse_dotenv",
    "resolve_api_key",
]

#: Public DeepSeek API root (the OpenAI-compatible surface).
DEFAULT_BASE_URL = "https://api.deepseek.com"

#: Default chat model.  ``deepseek-flash`` is the fast, low-cost DeepSeek-V4
#: Flash model; override with ``DEEPSEEK_MODEL`` (e.g. ``deepseek-v4-pro``).
DEFAULT_MODEL = "deepseek-flash"

_ENV_KEY = "DEEPSEEK_API_KEY"
_ENV_BASE_URL = "DEEPSEEK_BASE_URL"
_ENV_MODEL = "DEEPSEEK_MODEL"
_ENV_TIMEOUT = "DEEPSEEK_TIMEOUT_S"
_ENV_FILE = ".env"
_LEGACY_KEY_FILE = "api.py"

#: ``sk-`` tokens have no fixed length; stop at quotes/whitespace/punctuation.
_KEY_PATTERN = re.compile(r"sk-[A-Za-z0-9_\-]{8,}")


class DeepSeekError(AcousticBenchError):
    """Raised when the DeepSeek endpoint is unconfigured or the call fails."""


@dataclass(frozen=True)
class DeepSeekSettings:
    """Resolved connection settings for the DeepSeek chat endpoint."""

    api_key: str | None = None
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    timeout_s: float = 90.0
    max_tokens: int = 3000
    temperature: float = 0.3
    source: str = "unconfigured"
    """Human-readable provenance of the key (``env``, ``.env``, ``api.py``)."""

    @property
    def configured(self) -> bool:
        """Whether an API key is available."""
        return bool(self.api_key)

    @property
    def chat_url(self) -> str:
        """Full URL of the chat-completions endpoint."""
        return f"{self.base_url.rstrip('/')}/chat/completions"

    def describe(self) -> dict[str, Any]:
        """Return a JSON-safe description *without* the secret key."""
        return {
            "configured": self.configured,
            "source": self.source,
            "base_url": self.base_url,
            "model": self.model,
            "timeout_s": self.timeout_s,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
        }


@dataclass(frozen=True)
class DeepSeekReply:
    """One successful chat completion."""

    content: str
    model: str
    finish_reason: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    reasoning_tokens: int = 0
    latency_s: float = 0.0

    @property
    def usage(self) -> dict[str, int]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "reasoning_tokens": self.reasoning_tokens,
        }


# ---------------------------------------------------------------------------
# Configuration resolution
# ---------------------------------------------------------------------------
def parse_dotenv(path: Path) -> dict[str, str]:
    """Parse a minimal ``KEY=VALUE`` dotenv file (no interpolation/expansion).

    Lines starting with ``#`` and blank lines are skipped; matching single or
    double quotes around the value are stripped.  A malformed file yields the
    entries parsed so far instead of raising.
    """
    result: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return result
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            continue
        name, _, value = line.partition("=")
        name = name.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if name:
            result[name] = value
    return result


def _legacy_key(root: Path) -> str | None:
    """Extract a key from the legacy ``api.py`` placeholder, if present."""
    path = root / _LEGACY_KEY_FILE
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") or "sk-" not in stripped:
            continue
        # Only accept lines that look like an assignment, not documentation.
        if "=" not in stripped:
            continue
        match = _KEY_PATTERN.search(stripped)
        if match:
            return match.group(0)
    return None


def resolve_api_key(root: Path | None = None) -> tuple[str | None, str]:
    """Return ``(api_key, source)`` from environment, ``.env`` or legacy file."""
    environment = os.environ.get(_ENV_KEY, "").strip()
    if environment:
        return environment, "env"
    root = Path(root) if root is not None else repo_root()
    dotenv = parse_dotenv(root / _ENV_FILE)
    key = (dotenv.get(_ENV_KEY) or "").strip()
    if key:
        return key, ".env"
    legacy = _legacy_key(root)
    if legacy:
        return legacy, "api.py"
    return None, "unconfigured"


def _environment_value(name: str, dotenv: Mapping[str, str]) -> str | None:
    value = os.environ.get(name)
    if value:
        return value.strip()
    value = dotenv.get(name)
    if value:
        return value.strip()
    return None


def load_settings(root: Path | None = None) -> DeepSeekSettings:
    """Resolve the DeepSeek configuration (never raises)."""
    root = Path(root) if root is not None else repo_root()
    dotenv = parse_dotenv(root / _ENV_FILE)
    api_key, source = resolve_api_key(root)

    base_url = _environment_value(_ENV_BASE_URL, dotenv) or DEFAULT_BASE_URL
    model = _environment_value(_ENV_MODEL, dotenv) or DEFAULT_MODEL
    timeout_raw = _environment_value(_ENV_TIMEOUT, dotenv)
    try:
        timeout_s = float(timeout_raw) if timeout_raw else 90.0
    except ValueError:
        timeout_s = 90.0
    return DeepSeekSettings(
        api_key=api_key,
        base_url=base_url,
        model=model,
        timeout_s=timeout_s,
        source=source,
    )


# ---------------------------------------------------------------------------
# Chat completion
# ---------------------------------------------------------------------------
def _validate_messages(messages: Sequence[Mapping[str, str]]) -> list[dict[str, str]]:
    if not messages:
        raise DeepSeekError("The message list is empty.")
    cleaned: list[dict[str, str]] = []
    for message in messages:
        role = str(message.get("role", "")).strip()
        content = message.get("content")
        if role not in {"system", "user", "assistant"}:
            raise DeepSeekError(f"Unsupported message role: {role!r}")
        if not isinstance(content, str) or not content.strip():
            raise DeepSeekError("Every message needs non-empty string content.")
        cleaned.append({"role": role, "content": content})
    return cleaned


def _error_snippet(response: requests.Response) -> str:
    """Short, secret-free description of an HTTP error response."""
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload, Mapping):
        error = payload.get("error")
        if isinstance(error, Mapping):
            message = error.get("message") or error.get("type") or ""
            if message:
                return str(message)[:400]
        if isinstance(payload.get("message"), str):
            return payload["message"][:400]
    text = (response.text or "").strip()
    return text[:400] if text else f"HTTP {response.status_code}"


def chat_completion(
    messages: Sequence[Mapping[str, str]],
    *,
    settings: DeepSeekSettings | None = None,
    root: Path | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    retries: int = 2,
) -> DeepSeekReply:
    """Send one chat completion request and return the assistant reply.

    Parameters
    ----------
    messages:
        OpenAI-style message mappings with ``role`` and ``content``.
    settings:
        Pre-resolved settings; when omitted :func:`load_settings` is called.
    retries:
        Extra attempts on timeout / HTTP 429 / HTTP 5xx (exponential backoff).

    Raises
    ------
    DeepSeekError
        When no key is configured, the request fails, or the reply is empty.
    """
    settings = settings or load_settings(root)
    if not settings.configured:
        raise DeepSeekError(
            "No DeepSeek API key configured. Set DEEPSEEK_API_KEY (or add it to "
            ".env at the repository root) and reload the dashboard."
        )
    cleaned = _validate_messages(messages)
    payload: dict[str, Any] = {
        "model": settings.model,
        "messages": cleaned,
        "temperature": settings.temperature if temperature is None else float(temperature),
        "max_tokens": settings.max_tokens if max_tokens is None else int(max_tokens),
        "stream": False,
    }
    headers = {
        "Authorization": f"Bearer {settings.api_key}",
        "Content-Type": "application/json",
    }

    last_error: str = ""
    attempts = max(0, int(retries)) + 1
    started = time.monotonic()
    for attempt in range(attempts):
        try:
            response = requests.post(
                settings.chat_url,
                headers=headers,
                json=payload,
                timeout=settings.timeout_s,
            )
        except requests.RequestException as exc:  # network / timeout
            last_error = f"Network error: {type(exc).__name__}: {exc}"
            if attempt < attempts - 1:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise DeepSeekError(last_error) from exc

        if response.status_code == 200:
            break
        last_error = f"HTTP {response.status_code}: {_error_snippet(response)}"
        retryable = response.status_code == 429 or response.status_code >= 500
        if retryable and attempt < attempts - 1:
            time.sleep(1.5 * (attempt + 1))
            continue
        raise DeepSeekError(last_error)

    latency = time.monotonic() - started
    try:
        payload_json = response.json()
    except ValueError as exc:
        raise DeepSeekError("The DeepSeek endpoint returned invalid JSON.") from exc

    choices = payload_json.get("choices") or []
    if not choices:
        raise DeepSeekError("The DeepSeek reply contained no choices.")
    choice = choices[0] or {}
    message = choice.get("message") or {}
    content = str(message.get("content") or "").strip()
    if not content:
        raise DeepSeekError(
            "The DeepSeek reply was empty. The reasoning budget may have been "
            "exhausted; increase max_tokens or shorten the prompt."
        )
    usage = payload_json.get("usage") or {}
    details = usage.get("completion_tokens_details") or {}
    return DeepSeekReply(
        content=content,
        model=str(payload_json.get("model") or settings.model),
        finish_reason=str(choice.get("finish_reason") or ""),
        prompt_tokens=int(usage.get("prompt_tokens") or 0),
        completion_tokens=int(usage.get("completion_tokens") or 0),
        reasoning_tokens=int(details.get("reasoning_tokens") or 0),
        latency_s=latency,
    )
