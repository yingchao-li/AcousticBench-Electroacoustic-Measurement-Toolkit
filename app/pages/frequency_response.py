"""Page 2 — Frequency Response (Hha).

Hha curves in dB SPL at the fixed 11.2 mV receiver drive, with probe,
condition, family, device and subject filters; median versus individual
subjects; octave/third-octave band levels; band-level heatmap; comparison
overlay; and the persisted E01 result summary.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from acousticbench.exceptions import MeasurementError
from acousticbench.measurements.transfer import hha_band_levels, hha_db_spl
from acousticbench.stats.bands import octave_bands
from acousticbench.types import DEVICES, Condition, Probe
from app.components import filters, plotting, theme, ui
from app.components.data import result_for
from app.i18n import t

TITLE = "Frequency Response"
SUBTITLE = (
    "Hha — hearing-aid driver response at the eardrum in dB SPL at the 11.2 mV "
    "receiver drive, with median/individual curves and band-level summaries."
)


def _median_frame(cube) -> pd.DataFrame:
    levels = cube.level_array()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        median = np.nanmedian(levels, axis=(2, 3))
    frequencies = np.asarray(cube.freq_hz, dtype=float)
    keep = frequencies >= 50.0
    frames = []
    for device_index, device in enumerate(cube.devices):
        frames.append(
            pd.DataFrame(
                {
                    "frequency_hz": frequencies[keep],
                    "device_code": device.code,
                    "family": device.family,
                    "family_label": device.family_label,
                    "device": device.short_label,
                    "median_db": median[keep, device_index],
                }
            )
        )
    return pd.concat(frames, ignore_index=True).dropna(subset=["median_db"])


def _individual_frame(cube) -> pd.DataFrame:
    subject_means = cube.subject_level_means()
    frequencies = np.asarray(cube.freq_hz, dtype=float)
    keep = frequencies >= 50.0
    frames = []
    for device_index, device in enumerate(cube.devices):
        for subject_index, subject in enumerate(cube.subjects):
            values = subject_means[keep, device_index, subject_index]
            frames.append(
                pd.DataFrame(
                    {
                        "frequency_hz": frequencies[keep],
                        "family": device.family,
                        "device": device.short_label,
                        "subject": int(subject),
                        "level_db": values,
                    }
                )
            )
    return pd.concat(frames, ignore_index=True).dropna(subset=["level_db"])


def _curves_tab(
    dataset, probe, condition, families, devices, subjects, show_individual: bool
) -> dict[str, object]:
    theme.section_title(
        "Hha curves",
        "Median across the selected subjects and reinsertions (bold) and, optionally, the "
        "subject-level reinsertion means (thin lines).",
    )
    cube, error = ui.safe_call(
        hha_db_spl,
        dataset,
        probe=probe,
        condition=condition,
        families=families or None,
        device_codes=devices or None,
        subjects=subjects or None,
    )
    if error is not None or cube is None:
        theme.error_panel(
            t(
                "{error}<br/>The reference condition requires the <strong>reference probe</strong> "
                "and exists for earmolds only; choose a compatible probe/condition pair or exclude "
                "dome families for reference-probe views.",
                error=error,
            ),
            title="Hha cannot be computed for this probe/condition selection",
        )
        return {}
    median_frame = _median_frame(cube)
    if median_frame.empty:
        st.info(t("No valid Hha values exist for the current selection."))
        return {}
    median_frame = median_frame.assign(family_label=median_frame["family_label"].map(t))
    figure = plotting.curves_figure(
        median_frame,
        x="frequency_hz",
        y="median_db",
        series="family",
        title=t(
            "Hha median curves — {probe}, {condition} condition",
            probe=t(Probe(probe).label),
            condition=t(Condition(condition).label),
        ),
        y_title="Hha [dB SPL @ 11.2 mV]",
    )
    if show_individual:
        individual = _individual_frame(cube)
        for offset, (family, group) in enumerate(individual.groupby("family", sort=False)):
            exact_colour = plotting.family_colour(str(family), offset)
            for _, subject_group in group.groupby("subject", sort=False):
                figure.add_trace(
                    go.Scatter(
                        x=subject_group["frequency_hz"],
                        y=subject_group["level_db"],
                        mode="lines",
                        line=dict(color=exact_colour, width=0.6),
                        opacity=0.28,
                        showlegend=False,
                        hoverinfo="skip",
                    )
                )
    st.plotly_chart(figure, width="stretch")
    ui.download_frame(
        median_frame, "hha_median_curves_filtered.csv", "Download median curves (CSV)"
    )

    band_table = None
    with st.expander(t("Band levels (table)"), expanded=False):
        bands = tuple(st.session_state.get("fr_bands") or octave_bands())
        if bands:
            band_frame, band_error = ui.safe_call(
                hha_band_levels,
                dataset,
                bands,
                probe=probe,
                condition=condition,
                families=families or None,
                device_codes=devices or None,
                subjects=subjects or None,
            )
            if band_error is None and band_frame is not None:
                band_table = (
                    band_frame.loc[band_frame["valid"]]
                    .groupby(["family_label", "band", "band_center_hz"], as_index=False)[
                        "level_db"
                    ]
                    .median()
                    .sort_values(["band_center_hz", "family_label"])
                )
                band_table = band_table.assign(family_label=band_table["family_label"].map(t))
                st.dataframe(band_table, width="stretch", hide_index=True)
                ui.download_frame(
                    band_table, "hha_band_levels_filtered.csv", "Download band levels (CSV)"
                )
    return {"median_curves": median_frame, "band_levels": band_table}


def _band_tab(dataset, probe, condition, families, devices, subjects) -> dict[str, object]:
    theme.section_title(
        "Frequency-band levels",
        "Power-averaged Hha per band (the physically correct aggregation over DFT bins).",
    )
    bands = filters.band_set_widget("fr")
    st.session_state["fr_bands"] = bands
    band_frame, error = ui.safe_call(
        hha_band_levels,
        dataset,
        bands,
        probe=probe,
        condition=condition,
        families=families or None,
        device_codes=devices or None,
        subjects=subjects or None,
    )
    if error is not None or band_frame is None:
        theme.error_panel(t("Hha band levels unavailable: {error}", error=error))
        return {}
    valid = band_frame.loc[band_frame["valid"]]
    if valid.empty:
        st.info(t("No valid band levels for the current selection."))
        return {}
    summary = (
        valid.groupby(
            ["family", "family_label", "band", "band_center_hz"], as_index=False
        )["level_db"]
        .median()
        .sort_values(["band_center_hz", "family_label"])
    )
    metrics = {
        "bands": str(summary["band"].nunique()),
        "families": str(summary["family"].nunique()),
        "median_level": f"{summary['level_db'].median():.1f} dB SPL",
        "subjects": str(int(valid["subject"].nunique())),
    }
    theme.metric_cards(
        [
            ("Bands", metrics["bands"], None),
            ("Families", metrics["families"], None),
            ("Median level", metrics["median_level"], None),
            ("Subjects", metrics["subjects"], None),
        ]
    )
    summary = summary.assign(family_label=summary["family_label"].map(t))
    figure = plotting.band_bar_figure(
        summary,
        band="band",
        value="level_db",
        series="family",
        title=t("Band-level Hha per family"),
        x_title=t("Frequency band"),
        y_title="Hha [dB SPL @ 11.2 mV]",
        y_reference=None,
    )
    st.plotly_chart(figure, width="stretch")

    st.markdown(f"**{t('Band-level heatmap (median across subjects)')}**")
    heatmap = summary.assign(family=summary["family_label"])
    heat = plotting.heatmap_figure(
        heatmap,
        index="family",
        columns="band",
        value="level_db",
        title=t("Hha band levels [dB SPL]"),
        colorbar_title="dB SPL",
        colorscale="YlGnBu",
        zmid=None,
        height=380,
    )
    st.plotly_chart(heat, width="stretch")
    st.dataframe(summary, width="stretch", hide_index=True)
    ui.download_frame(
        summary, "hha_band_levels_summary_filtered.csv", "Download band summary (CSV)"
    )
    return {"summary": summary, "metrics": metrics}


def _comparison_tab(dataset, condition, families, subjects) -> pd.DataFrame | None:
    theme.section_title(
        "Comparison overlay",
        "Reference probe in both probe conditions: isolates the acoustic probe-tube presence "
        "effect (earmolds only, because no reference probe exists for domes).",
    )
    theme.warning_panel(
        t(
            "This comparison uses the reference probe tube, available for earmolds only. "
            "Dome families are excluded by design, not by data quality."
        ),
        title="Earmold-only comparison",
    )
    earmold_families = [
        family
        for family in (families or [])
        if family in {"closed_earmold", "vented_earmold", "nugget_earmold", "silicone_earmold"}
    ] or ["closed_earmold", "vented_earmold", "nugget_earmold", "silicone_earmold"]
    labels = {
        Condition.MEASUREMENT: "Measurement condition",
        Condition.REFERENCE: "Reference condition",
    }
    frames = []
    for condition_value in (Condition.MEASUREMENT, Condition.REFERENCE):
        label = labels[condition_value]
        cube, error = ui.safe_call(
            hha_db_spl,
            dataset,
            probe=Probe.REFERENCE,
            condition=condition_value,
            families=earmold_families,
            subjects=subjects or None,
        )
        if error is not None or cube is None:
            theme.error_panel(
                t(
                    "Cannot compute the {condition}: {error}",
                    condition=t(label),
                    error=error,
                )
            )
            return None
        frame = _median_frame(cube)
        frame["condition"] = label
        frames.append(frame)
    merged = pd.concat(frames, ignore_index=True)
    merged_display = merged.assign(
        condition_label=merged["condition"].map(t),
        family_label=merged["family_label"].map(t),
    )
    figure = plotting.curves_figure(
        merged_display,
        x="frequency_hz",
        y="median_db",
        series="family",
        dash="condition_label",
        title=t("Hha — reference vs measurement probe condition (reference probe)"),
        y_title="Hha [dB SPL @ 11.2 mV]",
    )
    st.plotly_chart(figure, width="stretch")
    pivot = merged.pivot_table(
        index=["family_label", "frequency_hz"],
        columns="condition",
        values="median_db",
    ).reset_index()
    pivot.columns.name = None
    measurement_label = labels[Condition.MEASUREMENT]
    reference_label = labels[Condition.REFERENCE]
    delta_column = "Delta (measurement - reference) [dB]"
    if {measurement_label, reference_label}.issubset(pivot.columns):
        pivot[delta_column] = pivot[measurement_label] - pivot[reference_label]
        pivot["family_label"] = pivot["family_label"].map(t)
        display_pivot = pivot.rename(
            columns={
                measurement_label: t(measurement_label),
                reference_label: t(reference_label),
                delta_column: t(delta_column),
                "family_label": t("Family"),
            }
        )
        with st.expander(t("Reference-vs-measurement difference (table)"), expanded=False):
            st.dataframe(display_pivot, width="stretch", hide_index=True, height=320)
            ui.download_frame(
                display_pivot, "hha_condition_comparison.csv", "Download comparison (CSV)"
            )
        return display_pivot
    return None


def render() -> None:
    """Render the Frequency Response page."""
    theme.page_header(TITLE, SUBTITLE, eyebrow="Hearing-aid driver response")
    dataset = ui.ensure_dataset()
    if dataset is None:
        return

    st.sidebar.markdown(f"### {t('Hha filters')}")
    probe = filters.probe_widget("fr", default=Probe.MEASUREMENT) or Probe.MEASUREMENT
    condition = st.sidebar.radio(
        t("Probe condition"),
        options=[Condition.MEASUREMENT, Condition.REFERENCE],
        index=0,
        format_func=lambda value: t(value.label),
        key="fr_condition",
        help=t("The reference condition is only meaningful with the reference probe (earmolds)."),
    )
    families = filters.families_widget("fr")
    subjects = filters.subjects_widget("fr", dataset)
    device_options = [
        device
        for device in DEVICES
        if device.family in set(families) and device.condition is condition
    ]
    devices = filters.device_widget("fr", device_options)
    show_individual = st.sidebar.checkbox(
        t("Show individual subjects"),
        value=False,
        help=t("Thin lines: subject-level mean over the three reinsertions."),
        key="fr_show_individual",
    )

    result = result_for("E01")
    metric_items = [
        ("Probe", t(Probe(probe).label), None),
        ("Condition", t(Condition(condition).label), None),
        (
            "Families selected",
            str(len(families) if families else len({device.family for device in DEVICES})),
            None,
        ),
        ("Subjects selected", str(len(subjects)), None),
        (
            "E01 status",
            t(result.status) if result is not None else t("not available"),
            "Persisted experiment E01 — Frequency Response.",
        ),
    ]
    theme.metric_cards(metric_items)

    tabs = st.tabs([t("Hha curves"), t("Band levels"), t("Comparison overlay")])
    curves_tables: dict[str, object] = {}
    band_tables: dict[str, object] = {}
    comparison_table: pd.DataFrame | None = None
    with tabs[0]:
        curves_tables = _curves_tab(
            dataset, probe, condition, families, devices, subjects, show_individual
        )
    with tabs[1]:
        band_tables = _band_tab(dataset, probe, condition, families, devices, subjects)
    with tabs[2]:
        comparison_table = _comparison_tab(dataset, condition, families, subjects)

    theme.section_title("Persisted E01 results")
    ui.result_summary_panel(result, code="E01", title=t("Frequency Response"))
    theme.footnote(
        t(
            "Hha is the eardrum pressure per fixed 11.2 mV receiver drive, expressed in dB SPL. "
            "It is a transfer-function magnitude, not an in-situ speech level."
        )
    )

    from app.components import ai_analysis as ai

    ai.render_ai_analysis(
        "frequency_response",
        context={
            "filters": {
                "probe": Probe(probe).label,
                "condition": Condition(condition).label,
                "families": list(families),
                "subjects": list(subjects),
                "device_codes": list(devices),
            },
            "metrics": {
                "probe": t(Probe(probe).label),
                "condition": t(Condition(condition).label),
                "families_selected": metric_items[2][1],
                "subjects_selected": metric_items[3][1],
                "e01_status": metric_items[4][1],
                **band_tables.get("metrics", {}),
            },
            "tables": {
                "median_curves": curves_tables.get("median_curves"),
                "band_levels": curves_tables.get("band_levels"),
                "band_summary": band_tables.get("summary"),
                "comparison": comparison_table,
            },
        },
        title=TITLE,
    )
