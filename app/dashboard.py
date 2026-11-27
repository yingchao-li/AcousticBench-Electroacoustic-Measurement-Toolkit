"""AcousticBench dashboard entrypoint.

Run from the repository root with::

    PYTHONPATH=src .venv/bin/python -m streamlit run app/dashboard.py

The script configures the page once, renders the branded sidebar with the live
data/results status, and delegates to the selected page through
``st.navigation``.  All heavy data access is cached in
:mod:`app.components.data`.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # allow ``import app.*`` regardless of launch cwd
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from app.components.data import (  # noqa: E402
    get_audit_state,
    get_config,
    get_dataset_state,
    get_results_state,
)
from app.components.theme import (  # noqa: E402
    BRAND_SUBTITLE,
    BRAND_TITLE,
    apply_theme,
    sidebar_brand,
    sidebar_status_line,
)
from app.i18n import language_selector, t  # noqa: E402
from app.pages import (  # noqa: E402
    acoustic_feedback,
    data_explorer,
    frequency_response,
    hearing_threshold,
    report_center,
    repeatability,
    signal_laboratory,
    statistical_analysis,
    validation,
)

PAGE_DEFINITIONS = (
    ("1. Data Explorer", "data-explorer", data_explorer.render),
    ("2. Frequency Response", "frequency-response", frequency_response.render),
    ("3. Acoustic Feedback", "acoustic-feedback", acoustic_feedback.render),
    ("4. Repeatability", "repeatability", repeatability.render),
    ("5. Hearing Threshold", "hearing-threshold", hearing_threshold.render),
    ("6. Statistical Analysis", "statistical-analysis", statistical_analysis.render),
    ("7. Signal Laboratory", "signal-laboratory", signal_laboratory.render),
    ("8. Validation", "validation", validation.render),
    ("9. Report Center", "report-center", report_center.render),
)


def _render_sidebar_status() -> None:
    """Sidebar block with data/results availability and environment facts."""
    config = get_config()
    st.sidebar.markdown(
        "<div style='font-size:.7rem;color:#8fa2b1;text-transform:uppercase;"
        f"letter-spacing:.14em;margin:.2rem 0 .45rem;'>{t('Workspace status')}</div>",
        unsafe_allow_html=True,
    )
    dataset_state = get_dataset_state()
    if dataset_state.dataset is not None:
        dataset = dataset_state.dataset
        sidebar_status_line(
            t("Dataset"),
            t("loaded {size:.0f} MB", size=dataset_state.size_mb),
            ok=True,
        )
        sidebar_status_line(
            t("Dimensions"),
            f"{dataset.frequency_hz.size} \u00d7 {len(dataset.devices)} "
            f"\u00d7 {dataset.subjects.size} \u00d7 {dataset.reinsertions.size}",
            ok=True,
        )
    else:
        sidebar_status_line(t("Dataset"), t("not available"), ok=False)

    audit_state = get_audit_state()
    if audit_state.audit is not None:
        audit = audit_state.audit
        sidebar_status_line(
            t("Data audit"),
            t(
                "{checks} checks \u00b7 {warnings} warn",
                checks=len(audit.findings),
                warnings=audit.n_warnings,
            ),
            ok=audit.n_errors == 0,
        )
    else:
        sidebar_status_line(t("Data audit"), t("not persisted"), ok=None)

    results_state = get_results_state()
    if results_state.results:
        completed = sum(1 for item in results_state.results if item.status == "completed")
        sidebar_status_line(
            t("Experiments"),
            t(
                "{completed} completed / {total} saved",
                completed=completed,
                total=len(results_state.results),
            ),
            ok=True,
        )
    else:
        sidebar_status_line(t("Experiments"), t("no saved results"), ok=False)
    sidebar_status_line(t("Reports"), str(config.reports_dir.name) + "/", ok=None)

    with st.sidebar.expander(t("Environment"), expanded=False):
        st.markdown(
            t(
                """
- Project: **{name} {version}**
- Repository root: `{root}`
- Data file: `{data_file}`
- Results: `{results}`
- Reports: `{reports}`
- Analysis: alpha {alpha:g}, {correction} correction,
  {n_resamples} bootstrap resamples
- Statistical unit: **{unit}**
                """,
                name=config.project.name,
                version=config.project.version,
                root=config.root,
                data_file=config.data_path.name,
                results=config.results_dir,
                reports=config.reports_dir,
                alpha=config.analysis.alpha,
                correction=config.analysis.correction,
                n_resamples=config.analysis.bootstrap.n_resamples,
                unit=config.analysis.unit_of_analysis,
            )
        )
        st.caption(
            t(
                "Dataset: Denk, Hackenberg & Husstedt (2026), CC BY 4.0. "
                "The MATLAB implementation was executed and numerically verified on "
                "R2026b; see docs/matlab_status.md."
            )
        )


def main() -> None:
    """Configure the page and run the selected dashboard page."""
    st.set_page_config(
        page_title=f"{BRAND_TITLE} \u2014 {t(BRAND_SUBTITLE)}",
        layout="wide",
        initial_sidebar_state="expanded",
        menu_items={
            "About": (
                f"{BRAND_TITLE} \u2014 {t(BRAND_SUBTITLE)}. "
                + t("Industrial electroacoustic measurement, validation and reporting toolkit.")
            )
        },
    )
    apply_theme()
    sidebar_brand()
    language_selector()
    _render_sidebar_status()
    st.sidebar.markdown("---")
    navigation = st.navigation(
        [
            st.Page(
                render,
                title=t(title),
                url_path=url_path,
                default=(index == 0),
            )
            for index, (title, url_path, render) in enumerate(PAGE_DEFINITIONS)
        ],
        position="sidebar",
    )
    navigation.run()


if __name__ == "__main__":
    main()
