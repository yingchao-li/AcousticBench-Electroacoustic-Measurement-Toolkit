#!/usr/bin/env python3
"""Headless smoke test for the Streamlit dashboard.

Runs every dashboard page through Streamlit's official :class:`AppTest` harness
(no browser, no server) in one or both UI languages and fails when a page raises
an exception.  This complements the pytest suite, which focuses on the analysis
library rather than the dashboard.

Each page is executed with ``st.navigation`` bypassed: the page module's
``render()`` is called directly, which is exactly what the navigation callback
does.  Dataset-backed pages therefore need ``Data.mat`` at the repository root;
the dashboard's error states are exercised instead when it is absent.

Usage::

    python scripts/smoke_dashboard.py                # all pages, zh
    python scripts/smoke_dashboard.py --language en  # English UI
    python scripts/smoke_dashboard.py --language both --require-ai
    python scripts/smoke_dashboard.py --pages validation report_center

Exit code 0 means every page rendered without an exception.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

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

PAGE_SOURCE = """
import sys
sys.path.insert(0, {root!r})
import app.components.theme as theme
theme.apply_theme()
import app.pages.{page} as page_module
page_module.render()
"""


def _run_page(page: str, language: str, timeout: float) -> dict[str, object]:
    from streamlit.testing.v1 import AppTest

    app_test = AppTest.from_string(
        PAGE_SOURCE.format(root=str(REPO_ROOT), page=page),
        default_timeout=timeout,
    )
    app_test.session_state["acb_language"] = language
    started = time.monotonic()
    app_test.run()
    elapsed = time.monotonic() - started
    titles = [str(element.value) for element in app_test.title]
    buttons = [str(element.label) for element in app_test.button]
    return {
        "page": page,
        "language": language,
        "title": titles[0] if titles else "(no title)",
        "tabs": len(app_test.tabs),
        "dataframes": len(app_test.dataframe),
        "buttons": len(buttons),
        "exceptions": [str(element.value) for element in app_test.exception],
        "elapsed_s": elapsed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--language",
        choices=("zh", "en", "both"),
        default="zh",
        help="UI language(s) to exercise (default: zh).",
    )
    parser.add_argument(
        "--pages",
        nargs="+",
        choices=PAGES,
        default=list(PAGES),
        help="Subset of pages to run (default: all).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=180.0,
        help="Per-page AppTest timeout in seconds (default: 180).",
    )
    parser.add_argument(
        "--require-ai",
        action="store_true",
        help="Fail when the DeepSeek panel button is missing (requires a configured key).",
    )
    args = parser.parse_args()

    os.environ.setdefault("MPLCONFIGDIR", str(REPO_ROOT / ".cache" / "matplotlib"))
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))

    languages = ("zh", "en") if args.language == "both" else (args.language,)
    failures = 0
    total = 0
    for language in languages:
        print(f"\n=== UI language: {language} ===")
        for page in args.pages:
            total += 1
            try:
                result = _run_page(page, language, args.timeout)
            except Exception as exc:  # noqa: BLE001 - report, don't crash the harness
                failures += 1
                print(f"FAIL {page}: harness error {type(exc).__name__}: {exc}")
                continue
            problems = []
            if result["exceptions"]:
                problems.append("; ".join(result["exceptions"])[:400])
            if args.require_ai and result["buttons"] == 0:
                problems.append("no AI analysis button rendered")
            status = "FAIL" if problems else "ok"
            if problems:
                failures += 1
            print(
                f"{status:4s} {page:22s} title={result['title']!r} "
                f"tabs={result['tabs']} frames={result['dataframes']} "
                f"buttons={result['buttons']} {result['elapsed_s']:.1f}s"
            )
            for problem in problems:
                print(f"     -> {problem}")

    print(f"\n{total - failures}/{total} page runs passed.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
