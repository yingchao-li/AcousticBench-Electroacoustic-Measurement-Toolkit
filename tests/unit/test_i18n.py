"""Tests for the dashboard localisation layer (``app/i18n.py``).

These tests import the ``app`` package (the dashboard, not the installable
toolkit) thanks to ``pythonpath = ["src", "."]`` in ``pyproject.toml``.  They
verify the catalogue mechanics, not the completeness of the translation: that
is enforced by ``scripts/check_i18n.py``.
"""

from __future__ import annotations

import json
import string
from pathlib import Path

import pytest

from app.i18n import (
    DEFAULT_LANGUAGE,
    LANGUAGES,
    SESSION_KEY,
    available_languages,
    get_language,
    reload_catalogues,
    set_language,
    t,
    translate,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
ZH_LOCALES = REPO_ROOT / "app" / "locales" / "zh"


def _zh_entries() -> dict[str, str]:
    entries: dict[str, str] = {}
    for path in sorted(ZH_LOCALES.rglob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(data, dict), f"{path} must contain a JSON object"
        for key, value in data.items():
            assert isinstance(key, str) and key.strip(), f"{path}: empty key"
            assert isinstance(value, str) and value.strip(), f"{path}: empty value for {key!r}"
            entries[key] = value
    return entries


def _placeholders(text: str) -> set[str]:
    result: set[str] = set()
    for _literal, field_name, spec, conversion in string.Formatter().parse(text):
        if field_name is None:
            continue
        result.add(f"{field_name}|{conversion or ''}|{spec}")
    return result


def test_languages_and_defaults() -> None:
    assert DEFAULT_LANGUAGE == "en"
    assert set(LANGUAGES) == {"zh", "en"}
    assert available_languages()["zh"] == "中文"


def test_get_language_falls_back_to_default(monkeypatch) -> None:
    monkeypatch.delenv("ACOUSTICBENCH_LANGUAGE", raising=False)
    assert get_language() == DEFAULT_LANGUAGE


def test_set_language_roundtrip_without_streamlit(monkeypatch) -> None:
    monkeypatch.delenv("ACOUSTICBENCH_LANGUAGE", raising=False)
    set_language("zh")
    try:
        assert get_language() == "zh"
        assert t("Data Explorer") == "数据浏览器"
    finally:
        monkeypatch.setenv("ACOUSTICBENCH_LANGUAGE", "en")
    monkeypatch.delenv("ACOUSTICBENCH_LANGUAGE", raising=False)
    assert t("Data Explorer") == "Data Explorer"


def test_explicit_translate_does_not_depend_on_active_language() -> None:
    assert translate("Data Explorer", "zh") == "数据浏览器"
    assert translate("Data Explorer", "en") == "Data Explorer"
    assert translate("Data Explorer", "de") == "Data Explorer"  # unknown → source


def test_missing_translation_falls_back_to_source() -> None:
    assert translate("A string that is intentionally not translated", "zh") == (
        "A string that is intentionally not translated"
    )
    assert translate("", "zh") == ""


def test_format_placeholders_are_substituted() -> None:
    rendered = translate("loaded {size:.0f} MB", "zh", size=12.6)
    assert rendered == "已加载 13 MB"


def test_bad_placeholder_returns_unformatted_translation() -> None:
    # ``unknown`` is not a placeholder of the source string, so formatting fails
    # gracefully instead of raising during a page render.
    assert translate("loaded {size:.0f} MB", "zh", other=1).startswith("已加载")


def test_catalogue_placeholders_match_source_strings() -> None:
    entries = _zh_entries()
    assert entries, "the zh catalogue must not be empty"
    mismatches: list[tuple[str, set[str], set[str]]] = []
    for source, translation in entries.items():
        if _placeholders(source) != _placeholders(translation):
            mismatches.append((source, _placeholders(source), _placeholders(translation)))
    assert not mismatches, f"placeholder mismatch: {mismatches[:5]}"


def test_reload_catalogues_drops_cache() -> None:
    first = translate("Data Explorer", "zh")
    reload_catalogues()
    assert translate("Data Explorer", "zh") == first


def test_session_state_key_is_stable() -> None:
    assert SESSION_KEY == "acb_language"


def test_page_catalogues_exist_for_all_pages() -> None:
    pages = {
        "data_explorer",
        "frequency_response",
        "acoustic_feedback",
        "repeatability",
        "hearing_threshold",
        "statistical_analysis",
        "signal_laboratory",
        "validation",
        "report_center",
    }
    existing = {path.stem for path in (ZH_LOCALES / "pages").glob("*.json")}
    assert pages.issubset(existing), f"missing page catalogues: {sorted(pages - existing)}"


@pytest.mark.parametrize(
    "source",
    [
        "Data Explorer",
        "Frequency Response",
        "Acoustic Feedback",
        "Repeatability",
        "Hearing Threshold",
        "Statistical Analysis",
        "Signal Laboratory",
        "Validation",
        "Report Center",
    ],
)
def test_navigation_titles_are_translated(source: str) -> None:
    translated = translate(source, "zh")
    assert translated != source
