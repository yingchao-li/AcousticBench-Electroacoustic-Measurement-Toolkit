"""Page 1 — Data Explorer.

Dataset provenance, persisted/fresh data-quality audit, validity masks, NaN
sessions, structural-validity rules, interactive filtering and raw/curve
inspection with CSV download.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import streamlit as st

from acousticbench.types import CONTAINER_ORDER, CONTAINERS, DEVICES, P_REF_PA, Probe
from app.components import filters, plotting, theme, ui
from app.components.data import (
    get_audit_state,
    get_config,
    get_dataset_state,
    get_results_state,
    run_audit_now,
)
from app.i18n import t

TITLE = "Data Explorer"
SUBTITLE = (
    "Dataset provenance and audit, measured-NaN and structural validity masks, and "
    "interactive raw-data inspection."
)


def _reference_for(container: str) -> float:
    """dB reference of a container (Pa for pressure data, 1.0 otherwise)."""
    unit = CONTAINERS[container].unit
    return P_REF_PA if "Pa" in unit else 1.0


def _metrics(state, audit, results_count: int) -> dict[str, object]:
    dataset = state.dataset
    if dataset is not None:
        info = dataset.info
        dimension_text = (
            f"{dataset.frequency_hz.size} × {len(dataset.devices)} × "
            f"{dataset.subjects.size} × {dataset.reinsertions.size}"
        )
        sha = (info.sha256 or "—")[:12]
        n_invalid = int(dataset.session_validity_summary()["n_invalid_sessions"].sum())
        file_label = f"{info.path.name} · {state.size_mb:.0f} MB"
    else:
        dimension_text = "—"
        sha = "—"
        n_invalid = 0
        file_label = t("not loaded")
    if audit is not None:
        n_passed = sum(1 for item in audit.findings if item.status == "PASS")
        audit_label = t(
            "{passed} / {total} passed", passed=n_passed, total=len(audit.findings)
        )
    else:
        audit_label = t("not persisted")
    theme.metric_cards(
        [
            ("Dataset file", file_label, "Loaded from the path configured in config/default.yaml."),
            ("Axes (freq × devices × subjects × reinsertions)", dimension_text, None),
            ("Invalid (all-NaN) sessions", f"{n_invalid}", "Excluded everywhere; never imputed."),
            ("Data audit checks", audit_label, "Persisted audit at results/audit/data_audit.json."),
            ("Saved experiments", f"{results_count}", "Directories with result.json under results/experiments."),
        ]
    )
    st.caption(t("Data fingerprint (SHA-256, first 12 characters): `{sha}`", sha=sha))
    return {
        "file": file_label,
        "axes": dimension_text,
        "sha256_prefix": sha,
        "n_invalid_sessions": n_invalid,
        "saved_experiments": results_count,
        "data_audit": audit_label,
    }


def _provenance_tab(dataset, audit) -> pd.DataFrame:
    theme.section_title(
        "Provenance",
        "Source publication, file fingerprint and the documented interpretation of the study design.",
    )
    provenance = (audit.provenance if audit is not None else {}) or {}
    file_info = (audit.dataset_summary.get("file", {}) if audit is not None else {}) or {}
    if dataset is not None and not file_info:
        file_info = dataset.info.to_dict()
    rows = [
        (t("Dataset"), "Denk, Hackenberg & Husstedt (2026)"),
        (t("Dataset DOI"), provenance.get("dataset_doi", "doi:10.5281/zenodo.20023285")),
        (t("Preprint DOI"), provenance.get("preprint_doi", "—")),
        (t("Authors"), provenance.get("authors", "Denk, Hackenberg & Husstedt")),
        (t("Licence"), provenance.get("licence", "CC BY 4.0")),
        (t("Documentation"), provenance.get("documentation", "Documentation.pdf")),
        (t("Data file"), str(file_info.get("path", get_config().data_path))),
        (t("Size [MB]"), f"{float(file_info.get('size_mb', 0.0)):.1f}"),
        (t("MAT format"), str(file_info.get("mat_format", "—"))),
        ("SHA-256", str(file_info.get("sha256", "—"))),
    ]
    frame = pd.DataFrame(rows, columns=[t("Field"), t("Value")])
    st.dataframe(
        frame,
        width="stretch",
        hide_index=True,
    )
    if dataset is not None:
        with st.expander(t("Dataset description"), expanded=False):
            st.code(dataset.describe(), language="text")
    theme.footnote(
        t(
            "Structural validity is a property of the study design, not of the data quality: "
            "values may exist in the file yet be physically meaningless for the analysed quantity. "
            "AcousticBench never imputes and never silently drops such values."
        )
    )
    return frame


def _validity_tab(dataset, audit) -> dict[str, object]:
    theme.section_title(
        "Validity masks and NaN sessions",
        "Two independent validity dimensions are combined: measured NaN (data provider) and "
        "structural validity (documented physical meaning).",
    )
    tables: dict[str, object] = {}
    if audit is not None:
        checks = audit.checks_frame()
        if not checks.empty:
            st.markdown(f"**{t('Persisted audit checks')}**")
            st.dataframe(checks, width="stretch", hide_index=True, height=300)
            tables["audit_checks"] = checks
        validity = audit.session_validity
        if validity is not None and not validity.empty:
            st.markdown(f"**{t('Session validity per container')}**")
            st.dataframe(validity, width="stretch", hide_index=True)
            tables["session_validity"] = validity
            invalid = audit.invalid_sessions
            st.markdown(
                t(
                    "**Invalid (all-NaN) sessions**: {count} rows. "
                    "They are excluded from every analysis.",
                    count=0 if invalid is None else len(invalid),
                )
            )
            if invalid is not None and not invalid.empty:
                groups = (
                    invalid.groupby(["container", "device"], as_index=False)
                    .size()
                    .rename(columns={"size": "n_invalid_sessions"})
                )
                st.dataframe(groups, width="stretch", hide_index=True, height=280)
                tables["invalid_sessions"] = groups
        structural = audit.structural_validity
        if structural is not None and not structural.empty:
            st.markdown(f"**{t('Structural validity rules')}**")
            columns = [
                column
                for column in (
                    "container",
                    "description",
                    "valid_conditions",
                    "valid_couplings",
                    "n_structurally_valid_devices",
                    "valid_device_codes",
                    "rationale",
                )
                if column in structural.columns
            ]
            displayed = structural[columns]
            st.dataframe(displayed, width="stretch", hide_index=True, height=340)
            tables["structural_rules"] = displayed
        return tables

    if dataset is None:
        theme.warning_panel(
            t(
                "Neither a persisted audit nor the measurement dataset is available, so validity "
                "information cannot be displayed. Provide <code>Data.mat</code> and run the audit."
            )
        )
        return tables
    st.markdown(f"**{t('Session validity per container (computed from the dataset)')}**")
    session_validity = dataset.session_validity_summary()
    st.dataframe(session_validity, width="stretch", hide_index=True)
    tables["session_validity"] = session_validity
    st.markdown(f"**{t('Structural validity rules')}**")
    rows = []
    for key in CONTAINER_ORDER:
        spec = CONTAINERS[key]
        valid_codes = [device.code for device in DEVICES if spec.structural_valid(device)]
        rows.append(
            {
                "container": key,
                "description": t(spec.description),
                "valid_conditions": (
                    ", ".join(sorted(condition.value for condition in spec.valid_conditions))
                    if spec.valid_conditions
                    else t("all")
                ),
                "valid_couplings": (
                    ", ".join(sorted(coupling.value for coupling in spec.valid_couplings))
                    if spec.valid_couplings
                    else t("all")
                ),
                "n_structurally_valid_devices": len(valid_codes),
                "valid_device_codes": ", ".join(str(code) for code in valid_codes),
                "rationale": spec.rationale,
            }
        )
    structural_frame = pd.DataFrame(rows)
    st.dataframe(structural_frame, width="stretch", hide_index=True, height=360)
    tables["structural_rules"] = structural_frame
    return tables


def _build_cube(dataset, key: str, probe: Probe | None, conditions, families, subjects, devices):
    """Select the inspection cube, applying the probe override if requested."""
    if key == "M_REUR":
        cube, error = ui.safe_call(dataset.reur, subjects=subjects or None)
        return cube, error
    selection = {
        "conditions": conditions or None,
        "families": families or None,
        "subjects": subjects or None,
        "device_codes": devices or None,
    }
    return ui.safe_call(dataset.get, key, **selection)


def _curves_tab(cube, key: str, reference: float) -> pd.DataFrame | None:
    theme.section_title(
        "Filtered level curves",
        "Median across the selected subjects and reinsertions; the frequency axis is "
        "logarithmic and bins below 50 Hz (not excited by the sweep) are hidden.",
    )
    levels = cube.level_array(reference=reference)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        median = np.nanmedian(levels, axis=(2, 3))
    frequencies = np.asarray(cube.freq_hz, dtype=float)
    keep = frequencies >= max(50.0, float(frequencies[1]) if frequencies.size > 1 else 50.0)
    if not keep.any():
        keep = np.ones_like(frequencies, dtype=bool)
    rows = []
    for device_index, device in enumerate(cube.devices):
        rows.append(
            pd.DataFrame(
                {
                    "frequency_hz": frequencies[keep],
                    "device_code": device.code,
                    "family": device.family,
                    "device": device.short_label,
                    "level_db": median[keep, device_index],
                }
            )
        )
    frame = pd.concat(rows, ignore_index=True).dropna(subset=["level_db"])
    if frame.empty:
        st.info(t("No finite levels are available for the current selection."))
        return None
    unit_label = CONTAINERS[key].unit_label
    figure = plotting.curves_figure(
        frame,
        x="frequency_hz",
        y="level_db",
        series="family",
        title=t("Median level per device — {key}", key=key),
        y_title=t("Level [{unit}]", unit=unit_label),
    )
    st.plotly_chart(figure, width="stretch")
    ui.download_frame(
        frame, f"{key}_filtered_median_curves.csv", "Download filtered median curves (CSV)"
    )
    return frame


def _raw_tab(cube, key: str, reference: float) -> pd.DataFrame | None:
    theme.section_title(
        "Raw values",
        "Filtered, validity-masked values in long format. Use the checkbox to load the table; "
        "the full filtered frame is downloadable as CSV.",
    )
    load_raw = st.checkbox(
        t("Load filtered raw value table"),
        value=False,
        help=t("May contain several hundred thousand rows for broad selections."),
    )
    if not load_raw:
        st.caption(t("Enable the checkbox to build the filtered long-format table."))
        return None
    levels = cube.level_array(reference=reference)
    n_freq, n_dev, n_subj, n_re = levels.shape
    finite = np.isfinite(levels)
    if not finite.any():
        st.info(t("The current selection contains no valid values."))
        return None
    freq_index, device_index, subject_index, reinsertion_index = np.nonzero(finite)
    axis_name = cube.axis_name
    device_codes = np.asarray([device.code for device in cube.devices])
    family_names = np.asarray([device.family for device in cube.devices])
    condition_names = np.asarray(
        [device.condition.value if device.condition is not None else "" for device in cube.devices]
    )
    frame = pd.DataFrame(
        {
            axis_name: np.asarray(cube.freq_hz)[freq_index],
            "device_code": device_codes[device_index],
            "family": family_names[device_index],
            "condition": condition_names[device_index],
            "subject": np.asarray(cube.subjects)[subject_index],
            "reinsertion": np.asarray(cube.reinsertions)[reinsertion_index],
            "level_db": levels[finite],
        }
    )
    st.caption(t("{count} valid rows for the current filter selection.", count=len(frame)))
    st.dataframe(frame.head(5000), width="stretch", hide_index=True, height=380)
    ui.download_frame(frame, f"{key}_filtered_values.csv", "Download filtered raw values (CSV)")
    return frame


def _audit_tab(audit, audit_state) -> pd.DataFrame | None:
    theme.section_title(
        "Data-quality audit",
        "Persisted audit artefact if available; otherwise the audit can be run in memory "
        "(fast, ~1–2 s) without modifying files on disk.",
    )
    if audit is None:
        theme.info_panel(
            t(
                "No persisted audit is available. Run the audit below to display the full "
                "data-quality report. The computed audit is held in memory only; the persisted "
                "artefact is produced by the data-audit command."
            )
        )
        if st.button(t("Run data audit now"), type="primary"):
            with st.spinner(t("Running the data-quality audit ...")):
                state = run_audit_now()
            st.session_state["de_audit_override"] = state
            st.rerun()
    override = st.session_state.get("de_audit_override")
    current = audit if audit is not None else (override.audit if override is not None else None)
    if current is None:
        if override is not None and override.error:
            theme.error_panel(override.error, title="Audit failed")
        return None
    summary = current.to_dict()["summary"]
    theme.metric_cards(
        [
            ("Checks", str(summary["n_checks"]), None),
            ("Passed", str(summary["n_passed"]), None),
            ("Warnings", str(summary["n_warnings"]), None),
            ("Errors", str(summary["n_errors"]), None),
        ]
    )
    source = (
        t("persisted artefact") if audit is not None else t("computed in memory")
    )
    theme.footnote(
        t(
            "Audit source: {source} · generated {generated}",
            source=source,
            generated=current.generated_at or "—",
        )
    )
    st.markdown(f"**{t('Automated checks')}**")
    checks = current.checks_frame()
    st.dataframe(checks, width="stretch", hide_index=True, height=320)
    if current.variables is not None and not current.variables.empty:
        with st.expander(t("Variables"), expanded=False):
            st.dataframe(current.variables, width="stretch", hide_index=True)
    if current.derived:
        with st.expander(t("Derived interpretation"), expanded=False):
            st.json(current.derived)
    return checks


def render() -> None:
    """Render the Data Explorer page."""
    theme.page_header(TITLE, SUBTITLE, eyebrow="Explore the dataset")
    config = get_config()
    state = get_dataset_state()
    audit_state = get_audit_state()
    results_state = get_results_state()
    dataset = ui.ensure_dataset()
    audit = audit_state.audit

    metrics_context = _metrics(state, audit, len(results_state.results))

    # Sidebar inspection filters -------------------------------------------------
    st.sidebar.markdown(f"### {t('Inspection filters')}")
    available_containers = [key for key in CONTAINER_ORDER]
    container = st.sidebar.selectbox(
        t("Data container"),
        options=available_containers,
        index=0,
        format_func=lambda key: f"{key} — {t(CONTAINERS[key].description)[:52]}",
        key="de_container",
    )
    probe = filters.probe_widget("de", default=None)
    key = container
    if probe is not None:
        key = "M_ha2edM" if probe is Probe.MEASUREMENT else "M_ha2edR"
        st.sidebar.caption(
            t(
                "Probe filter overrides the container: showing `{key}` "
                "({probe_label} eardrum pressure).",
                key=key,
                probe_label=t(probe.label),
            )
        )
    conditions = filters.condition_widget("de")
    families = filters.families_widget("de")
    subjects = filters.subjects_widget("de", dataset)
    device_options = (
        [device for device in DEVICES if device.family in set(families)]
        if families
        else list(DEVICES)
    )
    devices = filters.device_widget("de", device_options)

    cube = None
    cube_error = None
    if dataset is not None:
        cube, cube_error = _build_cube(dataset, key, probe, conditions, families, subjects, devices)
        if cube_error:
            theme.warning_panel(
                t(
                    "The current filter selection could not be applied: {error}. "
                    "Adjust the family/condition/device selection.",
                    error=cube_error,
                ),
                title="Empty selection",
            )

    tabs = st.tabs(
        [
            t("Overview & provenance"),
            t("Validity & NaN sessions"),
            t("Curves"),
            t("Raw values"),
            t("Audit"),
        ]
    )
    provenance_frame: pd.DataFrame | None = None
    validity_tables: dict[str, object] = {}
    curves_frame: pd.DataFrame | None = None
    raw_frame: pd.DataFrame | None = None
    audit_checks: pd.DataFrame | None = None
    with tabs[0]:
        provenance_frame = _provenance_tab(dataset, audit)
        if dataset is not None:
            theme.section_title("Containers")
            rows = []
            for container_key in CONTAINER_ORDER:
                spec = CONTAINERS[container_key]
                value = dataset.values(container_key)
                rows.append(
                    {
                        "container": container_key,
                        "shape": str(tuple(value.shape)),
                        "dtype": str(value.dtype),
                        "description": t(spec.description),
                        "unit": spec.unit,
                    }
                )
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    with tabs[1]:
        validity_tables = _validity_tab(dataset, audit)
    with tabs[2]:
        if cube is None:
            theme.info_panel(
                t(
                    "No measurement cube is available for the current selection. The dataset "
                    "must be loaded to inspect curves."
                )
            )
        else:
            curves_frame = _curves_tab(cube, key, _reference_for(key))
    with tabs[3]:
        if cube is None:
            theme.info_panel(t("No measurement cube is available for the current selection."))
        else:
            raw_frame = _raw_tab(cube, key, _reference_for(key))
    with tabs[4]:
        audit_checks = _audit_tab(audit, audit_state)

    theme.footnote(
        t(
            "All values are shown exactly as measured: NaN entries and structurally invalid entries "
            "are masked, never imputed. "
            "Configured analysis floor: {floor:g} dB.",
            floor=config.analysis.level_floor_db,
        )
    )

    from app.components import ai_analysis as ai

    ai.render_ai_analysis(
        "data_explorer",
        context={
            "filters": {
                "container": key,
                "probe": probe.label if probe is not None else "any",
                "conditions": [condition.label for condition in conditions],
                "families": list(families),
                "subjects": list(subjects),
                "device_codes": list(devices),
            },
            "metrics": metrics_context,
            "tables": {
                "provenance": provenance_frame,
                "session_validity": validity_tables.get("session_validity"),
                "structural_rules": validity_tables.get("structural_rules"),
                "filtered_curves": curves_frame,
                "raw_values": raw_frame,
                "audit_checks": audit_checks,
            },
        },
        title=TITLE,
    )
