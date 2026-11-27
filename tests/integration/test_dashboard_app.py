"""Headless regression tests for the Streamlit dashboard.

The dashboard is a front-end, not part of the installable analysis package, so
these tests focus on what a user would notice: every page must render without an
exception in the Chinese UI, and the optional AI panel must degrade gracefully
when no DeepSeek key is configured.

Streamlit's official ``AppTest`` harness is used (no browser, no server).  The
tests are marked ``integration`` and ``slow`` and need ``Data.mat`` only
indirectly: without the dataset the pages render their documented error states,
which is itself a valid render.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

pytest.importorskip("streamlit", reason="the dashboard smoke tests need Streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]

PAGES = (
    "data_explorer",
    "frequency_response",
    "acoustic_feedback",
    "repeatability",
    "hearing_threshold",
    "statistical_analysis",
    "signal_laboratory",
    "validation",
    "report_center",
)

_PAGE_SOURCE = """
import sys
sys.path.insert(0, {root!r})
import app.components.theme as theme
theme.apply_theme()
import app.pages.{page} as page_module
page_module.render()
"""


def _page_app(page: str, language: str = "zh") -> AppTest:
    os.environ.setdefault("MPLCONFIGDIR", str(REPO_ROOT / ".cache" / "matplotlib"))
    app_test = AppTest.from_string(
        _PAGE_SOURCE.format(root=str(REPO_ROOT), page=page),
        default_timeout=180,
    )
    app_test.session_state["acb_language"] = language
    return app_test


@pytest.mark.integration
@pytest.mark.slow
def test_dashboard_entrypoint_renders() -> None:
    """``app/dashboard.py`` (navigation + sidebar + default page) runs cleanly."""
    app_test = AppTest.from_file(str(REPO_ROOT / "app" / "dashboard.py"), default_timeout=180)
    app_test.run()
    assert not app_test.exception, [str(exc.value) for exc in app_test.exception]
    assert [title.value for title in app_test.title], "the default page must render a title"


@pytest.mark.integration
@pytest.mark.slow
@pytest.mark.parametrize("page", PAGES)
def test_each_dashboard_page_renders_in_chinese(page: str) -> None:
    """Every page renders in the Chinese UI without an exception."""
    app_test = _page_app(page)
    app_test.run()
    assert not app_test.exception, [str(exc.value) for exc in app_test.exception]
    titles = [str(title.value) for title in app_test.title]
    assert titles, f"{page} did not render a page title"
    assert any(not title.isascii() for title in titles), (
        f"{page} title is not localised to Chinese: {titles!r}"
    )


@pytest.mark.integration
@pytest.mark.slow
def test_ai_panel_degrades_without_api_key(monkeypatch) -> None:
    """The AI panel explains the missing configuration instead of failing."""
    from acousticbench.ai import DeepSeekSettings

    import app.components.ai_analysis as ai_analysis

    monkeypatch.setattr(
        ai_analysis, "load_settings", lambda: DeepSeekSettings(api_key=None)
    )
    app_test = _page_app("data_explorer")
    app_test.run()
    assert not app_test.exception, [str(exc.value) for exc in app_test.exception]
    rendered = " ".join(str(element.value) for element in app_test.markdown)
    assert "DeepSeek" in rendered or "AI 解读未配置" in rendered
    assert not app_test.button, "no AI button should be offered without a key"
