"""Page 8 — Validation.

Synthetic-benchmark accuracy versus acceptance targets (E09–E12), MATLAB–Python
agreement status (E15 — dynamic, derived from the persisted E15 result and the
current environment), the data audit check count, and the experiment status
index.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components import theme, ui
from app.components.data import (
    get_audit_state,
    get_config,
    get_results_state,
    run_audit_now,
)
from app.i18n import t

TITLE = "Validation"
SUBTITLE = (
    "Synthetic-benchmark accuracy against acceptance targets, cross-language MATLAB status, "
    "data-audit checks and the experiment status index."
)

#: Known experiment titles (used when the registry/result directory is incomplete).
_EXPECTED_TITLES: dict[str, str] = {
    "E01": "Frequency Response",
    "E02": "Probe Tube Measurement Bias",
    "E03": "Measurement Repeatability",
    "E04": "Inter-subject Variability",
    "E05": "Acoustic Feedback",
    "E06": "Real-Ear Response",
    "E07": "Hearing Threshold",
    "E08": "Statistical Comparison",
    "E09": "Synthetic Gain Validation",
    "E10": "Synthetic THD Validation",
    "E11": "Synthetic SNR Validation",
    "E12": "Synthetic Frequency-Response Validation",
    "E13": "Dynamic Compression",
    "E14": "Fault Injection",
    "E15": "MATLAB-Python Agreement",
    "E16": "Performance Benchmark",
}

_EXPECTED_CODES = [f"E{index:02d}" for index in range(1, 17)]


def _registry_titles() -> dict[str, str]:
    try:
        from acousticbench.experiments.registry import EXPERIMENTS

        return {code: spec.title for code, spec in EXPERIMENTS.items()}
    except Exception:  # noqa: BLE001 - registry is optional for this page
        return {}


def _status_table() -> tuple[pd.DataFrame, str | None, str | None]:
    """Merge the persisted index and the discovered result directories."""
    state = get_results_state()
    by_code = state.by_code
    titles = {**_EXPECTED_TITLES, **_registry_titles()}
    index_entries: dict[str, dict] = {}
    index_generated: str | None = None
    index_error: str | None = None
    if state.index is not None:
        index_generated = str(state.index.get("generated", ""))
        for entry in state.index.get("experiments", []):
            if isinstance(entry, dict) and entry.get("code"):
                index_entries[str(entry["code"])] = entry
    elif state.error:
        index_error = state.error

    codes = sorted(set(_EXPECTED_CODES) | set(by_code) | set(index_entries))
    rows = []
    for code in codes:
        result = by_code.get(code)
        entry = index_entries.get(code, {})
        if result is not None:
            rows.append(
                {
                    t("Code"): code,
                    t("Title"): result.title or titles.get(code, ""),
                    t("Status"): result.status,
                    t("Source"): "results directory",
                    t("Runtime [s]"): round(float(result.duration_s), 2),
                    t("Tables"): len(result.tables),
                    t("Figures"): len(getattr(result, "figure_paths", {}) or {}),
                    t("Warnings"): len(result.warnings),
                    t("Error"): result.error or "",
                }
            )
        elif entry:
            rows.append(
                {
                    t("Code"): code,
                    t("Title"): entry.get("title", titles.get(code, "")),
                    t("Status"): entry.get("status", "unknown"),
                    t("Source"): "experiment_index.json",
                    t("Runtime [s]"): entry.get("duration_s", ""),
                    t("Tables"): len(entry.get("tables", {}) or {}),
                    t("Figures"): len(entry.get("figures", []) or []),
                    t("Warnings"): len(entry.get("warnings", []) or []),
                    t("Error"): entry.get("error") or "",
                }
            )
        else:
            rows.append(
                {
                    t("Code"): code,
                    t("Title"): titles.get(code, ""),
                    t("Status"): "not run",
                    t("Source"): "\u2014",
                    t("Runtime [s]"): "",
                    t("Tables"): 0,
                    t("Figures"): 0,
                    t("Warnings"): 0,
                    t("Error"): "",
                }
            )
    return pd.DataFrame(rows), index_generated, index_error


def _synthetic_tab(results_state) -> None:
    theme.section_title(
        "Synthetic benchmark accuracy versus targets (E09\u2013E12)",
        "The synthetic suite has known ground truth; the acceptance targets below are only "
        "evaluated under the documented reference conditions (config/default.yaml).",
    )
    config = get_config()
    targets = dict(config.synthetic.targets or {})
    if targets:
        st.markdown(t("**Acceptance targets**"))
        st.dataframe(
            pd.DataFrame(
                [{t("Metric"): key, t("Target"): value} for key, value in targets.items()]
            ),
            width="stretch",
            hide_index=True,
        )
        with st.expander(t("Reference conditions"), expanded=False):
            st.json(dict(config.synthetic.reference_conditions or {}))

    for code, label in (
        ("E09", "Gain"),
        ("E10", "THD"),
        ("E11", "SNR"),
        ("E12", "Frequency response"),
    ):
        result = results_state.by_code.get(code)
        label_text = t(label)
        theme.section_title(
            t("{code} \u2014 synthetic {label} validation", code=code, label=label_text)
        )
        if result is None:
            theme.info_panel(
                t(
                    "Experiment <strong>{code}</strong> ({label}) has not been run yet, so no "
                    "accuracy metrics are available. Run the synthetic validation experiments to "
                    "populate <code>results/experiments/</code>; the page will then show the "
                    "measured errors against the targets above.",
                    code=code,
                    label=label_text,
                )
            )
            continue
        ui.result_summary_panel(result, code=code, title=label_text, expanded=False)
        metrics = ui.result_metrics_frame(result)
        if not metrics.empty:
            st.dataframe(
                metrics, width="stretch", hide_index=True, height=min(420, 60 + 28 * len(metrics))
            )
            ui.download_frame(
                metrics,
                f"{code}_metrics.csv",
                t("Download {code} metrics (CSV)", code=code),
            )

    theme.section_title("Other DSP/validation experiments")
    for code in ("E13", "E14", "E16"):
        result = results_state.by_code.get(code)
        ui.result_summary_panel(result, code=code, title=_EXPECTED_TITLES.get(code, ""))


def _current_matlab_executable() -> str | None:
    """Return the detected MATLAB executable, or ``None`` (never raises)."""
    try:
        from acousticbench.validation.cross_language import matlab_executable

        return matlab_executable()
    except Exception:  # noqa: BLE001 - the page renders whichever state applies
        return None


def _matlab_overview(results_state) -> dict:
    """Derive the MATLAB/E15 status shown on the page (never fabricated)."""
    result = results_state.by_code.get("E15")
    metrics: dict = dict(getattr(result, "metrics", {}) or {}) if result is not None else {}
    executed = str(metrics.get("matlab_status", "")).lower() == "executed"
    executable = metrics.get("matlab_executable") or _current_matlab_executable()
    matched = metrics.get("matlab_matched_test_ids")
    expected = metrics.get("expected_test_ids")
    if executed:
        value = t("executed")
        help_text = t(
            "E15 executed MATLAB on {executable}; {matched}/{expected} comparable rows passed.",
            executable=executable or "MATLAB",
            matched=matched if matched is not None else "\u2014",
            expected=expected if expected is not None else "\u2014",
        )
    elif executable:
        value = t("installed, E15 not run")
        help_text = t("MATLAB is installed, but E15 has not been executed in this checkout.")
    else:
        value = t("unavailable")
        help_text = t("Cross-language agreement cannot be verified here.")
    return {
        "result": result,
        "metrics": metrics,
        "executed": executed,
        "executable": executable,
        "matched": matched,
        "expected": expected,
        "agreement_passed": metrics.get("matlab_agreement_passed"),
        "value": value,
        "help": help_text,
    }


def _matlab_tab(results_state) -> None:
    theme.section_title(
        "MATLAB\u2013Python agreement (E15)",
        "Status is derived from the persisted E15 result and the local environment; nothing is "
        "claimed unless it was actually executed.",
    )
    config = get_config()
    tolerances = config.get("experiments.params.E15.tolerances", {}) or {}
    overview = _matlab_overview(results_state)
    result = overview["result"]
    metrics = overview["metrics"]
    executed = overview["executed"]
    agreement_passed = overview["agreement_passed"]
    executable = overview["executable"]
    matched = overview["matched"]
    expected = overview["expected"]
    matlab_error = metrics.get("matlab_error")

    if executed:
        theme.metric_cards(
            [
                (t("MATLAB status"), t("executed"), t("Experiment E15 executed the MATLAB export.")),
                (
                    t("Comparable rows"),
                    f"{matched}/{expected}" if matched and expected else "\u2014",
                    t("Rows emitted by MATLAB and compared against Python."),
                ),
                (
                    t("Agreement"),
                    t("passed") if agreement_passed else t("failed"),
                    t("Outcome of the configured agreement tolerances."),
                ),
                (t("MATLAB executable"), str(executable or "\u2014"), None),
            ]
        )
        theme.info_panel(
            t(
                "<strong>MATLAB execution verified.</strong> E15 ran the reference MATLAB "
                "implementation on <code>{executable}</code>: {matched} of {expected} comparable "
                "rows passed the configured tolerances. The persisted result and the maximum "
                "differences are shown below.",
                executable=executable or "MATLAB",
                matched=matched if matched is not None else "\u2014",
                expected=expected if expected is not None else "\u2014",
            )
        )
        differences = metrics.get("matlab_comparison_max_abs_diff") or {}
        if isinstance(differences, dict) and differences:
            st.markdown(t("**Maximum absolute differences (MATLAB vs Python)**"))
            st.dataframe(
                pd.DataFrame(
                    [
                        {t("Quantity"): key, t("Max |\u0394|"): f"{float(value):.3g}"}
                        for key, value in differences.items()
                    ]
                ),
                width="stretch",
                hide_index=True,
            )
    elif executable:
        theme.warning_panel(
            t(
                "MATLAB is installed at <code>{path}</code>, but no executed E15 result exists in "
                "this checkout. Run the cross-language validation to populate "
                "<code>results/validation/</code>; this panel will then show the measured "
                "agreement. No agreement result is claimed until then.",
                path=executable,
            ),
            title="MATLAB status",
        )
        if matlab_error:
            theme.error_panel(str(matlab_error), title=t("E15 execution error"))
    else:
        theme.error_panel(
            t(
                "<strong>MATLAB is not available in this environment.</strong> Experiment E15 "
                "(MATLAB\u2013Python agreement) therefore cannot be executed and the numerical "
                "agreement between the reference MATLAB implementation and this Python "
                "implementation is <strong>not verified</strong> by this toolkit. No agreement "
                "result is claimed or fabricated here."
            ),
            title="MATLAB status",
        )

    if tolerances:
        st.markdown(
            t("**Configured agreement tolerances (evaluated by E15)**")
            if executed
            else t("**Configured agreement tolerances (not evaluated)**")
        )
        st.dataframe(
            pd.DataFrame(
                [{t("Quantity"): key, t("Tolerance"): value} for key, value in tolerances.items()]
            ),
            width="stretch",
            hide_index=True,
        )
    matlab_dir = config.root / "matlab"
    if matlab_dir.is_dir():
        scripts = sorted(path.name for path in matlab_dir.rglob("*") if path.is_file())
        st.markdown(
            t(
                "Reference MATLAB material is present under `{directory}` ({count} file(s)); it "
                "was executed by E15.",
                directory=matlab_dir,
                count=len(scripts),
            )
            if executed
            else t(
                "Reference MATLAB material is present under `{directory}` ({count} file(s)); it "
                "was not executed because MATLAB is unavailable.",
                directory=matlab_dir,
                count=len(scripts),
            )
        )
        with st.expander(
            t("Reference MATLAB files") if executed else t("Reference MATLAB files (not executed)"),
            expanded=False,
        ):
            st.code("\n".join(scripts) or t("(empty)"), language="text")

    if result is None:
        theme.info_panel(
            t(
                "No E15 result artefact exists yet. Run the cross-language validation and this "
                "panel will show the measured magnitude/phase/level agreement against the "
                "tolerances above."
            )
        )
    else:
        ui.result_summary_panel(
            result, code="E15", title=t("MATLAB-Python Agreement"), expanded=True
        )


def _audit_tab(audit_state) -> None:
    theme.section_title(
        "Data audit checks",
        "Number of automated data-quality checks, their outcome and the invalid-session summary.",
    )
    audit = audit_state.audit
    if audit is None:
        theme.warning_panel(
            t(
                "No persisted audit is available. Run the audit below to display the check count. "
                "The computed audit is held in memory only."
            ),
            title="Audit not persisted",
        )
        if st.button(t("Run data audit now"), type="primary", key="val_run_audit"):
            with st.spinner(t("Running the data-quality audit ...")):
                state = run_audit_now()
            st.session_state["val_audit_override"] = state
            st.rerun()
        override = st.session_state.get("val_audit_override")
        if override is not None and override.error:
            theme.error_panel(override.error, title="Audit failed")
        elif override is not None:
            audit = override.audit
        if audit is None:
            return
    n_passed = sum(1 for item in audit.findings if item.status == "PASS")
    theme.metric_cards(
        [
            ("Automated checks", str(len(audit.findings)), None),
            ("Passed", str(n_passed), None),
            ("Warnings", str(audit.n_warnings), None),
            ("Errors", str(audit.n_errors), None),
            (
                "Invalid (NaN) sessions",
                str(0 if audit.invalid_sessions is None else len(audit.invalid_sessions)),
                "Excluded from all analyses.",
            ),
        ]
    )
    st.markdown(t("**Checks**"))
    st.dataframe(audit.checks_frame(), width="stretch", hide_index=True, height=360)
    if audit.session_validity is not None and not audit.session_validity.empty:
        st.markdown(t("**Session validity per container**"))
        st.dataframe(audit.session_validity, width="stretch", hide_index=True)


def render() -> None:
    """Render the Validation page."""
    theme.page_header(TITLE, SUBTITLE, eyebrow="Verification & validation")
    config = get_config()
    audit_state = get_audit_state()
    results_state = get_results_state()
    status_frame, index_generated, index_error = _status_table()

    completed = int((status_frame[t("Status")] == "completed").sum())
    failed = int((status_frame[t("Status")] == "failed").sum())
    not_run = int((status_frame[t("Status")] == "not run").sum())
    audit = audit_state.audit
    audit_label = (
        t("{count} checks", count=len(audit.findings)) if audit is not None else t("not persisted")
    )
    matlab_overview = _matlab_overview(results_state)
    theme.metric_cards(
        [
            (
                "Experiments completed",
                str(completed),
                "Across all discovered result artefacts.",
            ),
            ("Failed experiments", str(failed), "Failures are reported, never hidden."),
            ("Not run", str(not_run), "No result artefact found yet."),
            ("Data audit", audit_label, "Persisted at results/audit/data_audit.json."),
            ("MATLAB", matlab_overview["value"], matlab_overview["help"]),
        ]
    )

    if index_error:
        theme.warning_panel(
            t(
                "The experiment index could not be read: {error}. The status table below was "
                "reconstructed from the result directories instead.",
                error=index_error,
            ),
            title="Index unavailable",
        )
    if index_generated:
        theme.footnote(
            t(
                "Experiment index generated at {generated}. The table merges the persisted index "
                "with the result directories that exist now.",
                generated=index_generated,
            )
        )

    tabs = st.tabs(
        [
            t("Synthetic benchmark (E09\u2013E12)"),
            t("MATLAB agreement (E15)"),
            t("Data audit checks"),
            t("Experiment status index"),
        ]
    )
    with tabs[0]:
        _synthetic_tab(results_state)
    with tabs[1]:
        _matlab_tab(results_state)
    with tabs[2]:
        _audit_tab(audit_state)
    with tabs[3]:
        theme.section_title(
            "Experiment status",
            "Status of every expected experiment. A missing result means the experiment has not "
            "been run in this checkout; it is never reported as passed or failed.",
        )
        st.dataframe(status_frame, width="stretch", hide_index=True, height=560)
        ui.download_frame(
            status_frame, "experiment_status.csv", "Download status table (CSV)"
        )
        st.caption(
            t(
                "Synthetic suite configuration: {cases} cases, seed {seed}, fs {fs} Hz, duration "
                "{duration:g} s.",
                cases=config.synthetic.n_cases,
                seed=config.synthetic.seed,
                fs=config.synthetic.fs_hz,
                duration=config.synthetic.duration_s,
            )
        )

    from app.components import ai_analysis as ai

    ai.render_ai_analysis(
        "validation",
        context={
            "synthetic_targets": dict(config.synthetic.targets or {}),
            "cross_language": {
                "matlab_available": bool(matlab_overview["metrics"].get("matlab_available")),
                "matlab_status": matlab_overview["metrics"].get("matlab_status") or "not_run",
                "matlab_agreement_passed": matlab_overview["agreement_passed"],
                "matched_rows": matlab_overview["matched"],
                "expected_rows": matlab_overview["expected"],
                "e15_persisted": results_state.by_code.get("E15") is not None,
                "tolerances": config.get("experiments.params.E15.tolerances", {}) or {},
            },
            "experiments": status_frame,
        },
        title=TITLE,
    )
