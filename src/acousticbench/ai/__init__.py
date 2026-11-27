"""Optional generative-AI helpers.

The dashboard can optionally ask a DeepSeek chat model to *explain* the
analysis that a page has just computed (what the quantity means physically or
statistically, and what the current numbers imply).  This package holds the
transport layer only: it is deliberately small, dependency-light (``requests``)
and never imports Streamlit.

The feature is opt-in and network-bound:

* it requires an API key (``DEEPSEEK_API_KEY``, a repository-root ``.env``
  file, or the legacy ``api.py`` placeholder file),
* its output is a narrative interpretation, **not** a validated numerical
  result of the toolkit, and
* no toolkit analysis depends on it: everything works with the AI feature
  unconfigured or offline.

See :mod:`acousticbench.ai.deepseek` for configuration and the request API.
"""

from __future__ import annotations

from acousticbench.ai.deepseek import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    DeepSeekError,
    DeepSeekReply,
    DeepSeekSettings,
    chat_completion,
    load_settings,
    resolve_api_key,
)

__all__ = [
    "DEFAULT_BASE_URL",
    "DEFAULT_MODEL",
    "DeepSeekError",
    "DeepSeekReply",
    "DeepSeekSettings",
    "chat_completion",
    "load_settings",
    "resolve_api_key",
]
