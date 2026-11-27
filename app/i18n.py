"""Runtime localisation for the Streamlit dashboard.

Design
------
The dashboard is written in English and the **English source string is the
translation key**.  :func:`t` looks the string up in the active language
catalogue (``app/locales/<language>/**/*.json``) and returns the translation,
falling back to the English source when no entry exists.  A partially
translated UI therefore never breaks, and new strings can be added one at a
time.

Supported languages are listed in :data:`LANGUAGES`; the user switches at
runtime with the sidebar widget rendered by :func:`language_selector`.  The
selection is stored in ``st.session_state["acb_language"]`` so it survives
Streamlit reruns.  Outside a Streamlit runtime (tests, scripts) the language
can be set with :func:`set_language` or ``$ACOUSTICBENCH_LANGUAGE``.

Templates
---------
Dynamic strings stay translatable by using ``str.format`` placeholders; pass
the values as keyword arguments::

    t("Loaded {size:.0f} MB", size=12.5)

Literal braces must be doubled (``{{`` / ``}}``) as usual.  If a translation
has mismatched placeholders, the unformatted translation is returned rather
than raising during a page render.

Tech notes
----------
* Catalogues are loaded once per process and cached.  Editing a JSON file
  requires a dashboard restart (or :func:`reload_catalogues`).
* ``t`` must be called at render time, never at import time, because the
  language can change between reruns.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

__all__ = [
    "DEFAULT_LANGUAGE",
    "LANGUAGES",
    "SESSION_KEY",
    "available_languages",
    "get_language",
    "language_selector",
    "reload_catalogues",
    "set_language",
    "t",
    "translate",
]

#: Catalogue directory: ``app/locales/<language>/``.
_LOCALES_DIR = Path(__file__).resolve().parent / "locales"

#: Default UI language. Public deployments open in English; users can switch
#: to Chinese from the persistent sidebar selector.
DEFAULT_LANGUAGE = "en"

#: Supported languages: ISO code → label shown in the sidebar.
LANGUAGES: dict[str, str] = {"en": "English", "zh": "中文"}

#: ``st.session_state`` key holding the active language.
SESSION_KEY = "acb_language"

_ENV_LANGUAGE = "ACOUSTICBENCH_LANGUAGE"
_CATALOGUES: dict[str, dict[str, str]] = {}


def _read_catalogue_file(path: Path) -> dict[str, str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:  # pragma: no cover - defensive
        raise RuntimeError(f"Invalid translation catalogue {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"Translation catalogue {path} must contain a JSON object.")
    return {str(key): str(value) for key, value in data.items() if isinstance(value, str)}


def _load_catalogue(language: str) -> dict[str, str]:
    """Load and cache the merged catalogue of one language."""
    if language in _CATALOGUES:
        return _CATALOGUES[language]
    catalogue: dict[str, str] = {}
    root = _LOCALES_DIR / language
    if root.is_dir():
        for path in sorted(root.rglob("*.json")):
            catalogue.update(_read_catalogue_file(path))
    _CATALOGUES[language] = catalogue
    return catalogue


def reload_catalogues() -> None:
    """Drop the in-process cache (useful in tests and during development)."""
    _CATALOGUES.clear()


def available_languages() -> dict[str, str]:
    """Return the supported languages as ``{code: label}``."""
    return dict(LANGUAGES)


def _streamlit_session_state():
    """Return the Streamlit session-state proxy, or ``None`` outside a script run."""
    try:
        import streamlit as st
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        if get_script_run_ctx() is None:  # bare-mode import (tests, scripts)
            return None
        return st.session_state
    except Exception:  # noqa: BLE001 - headless use is supported
        return None


def get_language() -> str:
    """Return the active language code (``"en"`` by default)."""
    value: Any = None
    state = _streamlit_session_state()
    if state is not None:
        try:
            value = state.get(SESSION_KEY)
        except Exception:  # noqa: BLE001 - defensive
            value = None
    if value is None:
        value = os.environ.get(_ENV_LANGUAGE)
    return value if value in LANGUAGES else DEFAULT_LANGUAGE


def set_language(language: str) -> None:
    """Set the active language (``"zh"`` or ``"en"``)."""
    if language not in LANGUAGES:
        raise ValueError(f"Unsupported language {language!r}; expected one of {tuple(LANGUAGES)}.")
    state = _streamlit_session_state()
    if state is not None:
        state[SESSION_KEY] = language
    else:
        os.environ[_ENV_LANGUAGE] = language


def language_selector() -> None:
    """Render the sidebar language selector (persisted in session state)."""
    import streamlit as st

    st.sidebar.selectbox(
        "界面语言 / Language",
        options=list(LANGUAGES),
        format_func=lambda code: LANGUAGES.get(code, code),
        key=SESSION_KEY,
        help="切换仪表盘界面语言；技术指标名与数值单位保持不变。 / Switch the dashboard UI language. Metric names and units stay as published.",
    )


def translate(text: str, language: str | None = None, **kwargs: Any) -> str:
    """Translate one English source string into ``language`` (explicit or active)."""
    if not text:
        return text
    catalogue = _load_catalogue(language or get_language())
    translated = catalogue.get(text, text)
    if kwargs:
        try:
            return translated.format(**kwargs)
        except (KeyError, IndexError, ValueError):  # pragma: no cover - defensive
            return translated
    return translated


def t(text: str, **kwargs: Any) -> str:
    """Translate ``text`` into the active UI language (format ``kwargs`` if given)."""
    return translate(text, **kwargs)
