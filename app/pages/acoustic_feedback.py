"""Page 3 — Acoustic Feedback.

The feedback path ``M_ha2haf`` (hearing-aid driver to hearing-aid microphone)
in dB SPL at the fixed 11.2 mV receiver drive: family/condition curves, band
levels and the reference-vs-measurement condition comparison.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import streamlit as st

from acousticbench.stats.bands import octave_bands
from acousticbench.types import Condition, P_REF_PA
from app.components import filters, plotting, theme, ui
from app.components.data import get_dataset_state, result_for
from app.i18n import t

TITLE = "Acoustic Feedback"
SUBTITLE = (
    "Feedback path response between the hearing-aid receiver and its own microphone "
    "(M_ha2haf), by earpiece family and probe condition."
)


def _selection_frame(cube) -> pd.DataFrame:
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
                    "family_label": t(device.family_label),
                    "condition": device.condition.label if device.condition else "—",
                    "condition_label": t(device.condition.label) if device.condition else "—",
                    "device": device.short_label,
                    "level_db": median[keep, device_index],
                }
            )
        )
    return pd.concat(frames, ignore_index=True).dropna(subset=["level_db"])


def _feedback_cube(dataset, conditions, families, subjects):
    cube, error = ui.safe_call(
        dataset.get,
        "M_ha2haf",
        conditions=conditions or None,
        families=families or None,
        subjects=subjects or None,
    )
    if error is not None or cube is None:
        return None, error
    return (
        cube.magnitude_db(reference=P_REF_PA, unit_label="dB SPL @ 11.2 mV", name="Feedback path"),
        None,
    )


def render() -> None:
    """Render the Acoustic Feedback page."""
    theme.page_header(TITLE, SUBTITLE, eyebrow="Feedback path")
    dataset = ui.ensure_dataset()
    if dataset is None:
        return

    st.sidebar.markdown(f"### {t('Feedback filters')}")
    conditions = filters.condition_widget("fb")
    families = filters.families_widget("fb")
    subjects = filters.subjects_widget("fb", dataset)

    cube, error = _feedback_cube(dataset, conditions, families, subjects)
    if error is not None or cube is None:
        theme.error_panel(t("The feedback path could not be computed: {error}", error=error))
        return
    frame = _selection_frame(cube)
    if frame.empty:
        st.info(t("No valid feedback-path values for the current selection."))

    metrics = {
        "conditions": str(frame["condition"].nunique()),
        "families": str(frame["family"].nunique()),
        "subjects": str(int(cube.subjects.size)),
        "median_level": f"{frame['level_db'].median():.1f} dB SPL",
    }
    theme.metric_cards(
        [
            ("Conditions", metrics["conditions"], None),
            ("Families", metrics["families"], None),
            ("Subjects", metrics["subjects"], None),
            ("Median level", metrics["median_level"], None),
        ]
    )

    band_summary: pd.DataFrame | None = None
    delta_summary: pd.DataFrame | None = None
    tabs = st.tabs([t("Curves"), t("Band levels"), t("Reference vs measurement")])
    with tabs[0]:
        theme.section_title(
            "Feedback path curves",
            "Median across the selected subjects; solid and dashed lines distinguish the probe "
            "conditions because the hearing-aid microphone is measured in both.",
        )
        figure = plotting.curves_figure(
            frame,
            x="frequency_hz",
            y="level_db",
            series="family",
            dash="condition_label",
            title=t("Feedback path Hfb [dB SPL @ 11.2 mV]"),
            y_title="Hfb [dB SPL @ 11.2 mV]",
        )
        st.plotly_chart(figure, width="stretch")
        ui.download_frame(frame, "feedback_path_curves_filtered.csv", "Download curves (CSV)")
    with tabs[1]:
        theme.section_title(
            "Band levels",
            "Power-averaged feedback-path levels; select one condition to compare families.",
        )
        band_condition = st.selectbox(
            t("Condition for band levels"),
            options=[Condition.MEASUREMENT, Condition.REFERENCE],
            index=0,
            format_func=lambda value: t(value.label),
            key="fb_band_condition",
        )
        transfer_cube, transfer_error = ui.safe_call(
            dataset.get,
            "M_ha2haf",
            conditions=[band_condition],
            families=families or None,
            subjects=subjects or None,
        )
        bands = tuple(octave_bands())
        if transfer_error is not None or transfer_cube is None:
            theme.error_panel(t("Band levels unavailable: {error}", error=transfer_error))
        else:
            band_frame, band_error = ui.safe_call(
                transfer_cube.band_levels, bands, reference=P_REF_PA
            )
            if band_error is not None or band_frame is None:
                theme.error_panel(t("Band levels unavailable: {error}", error=band_error))
            else:
                valid = band_frame.loc[band_frame["valid"]]
                band_summary = (
                    valid.groupby(
                        ["family", "family_label", "band", "band_center_hz"], as_index=False
                    )["level_db"]
                    .median()
                    .sort_values(["band_center_hz", "family_label"])
                )
                band_summary = band_summary.assign(
                    family_label=band_summary["family_label"].map(t)
                )
                figure = plotting.band_bar_figure(
                    band_summary,
                    band="band",
                    value="level_db",
                    series="family",
                    title=t(
                        "Feedback path band levels — {condition} condition",
                        condition=t(band_condition.label),
                    ),
                    x_title=t("Frequency band"),
                    y_title="Hfb [dB SPL @ 11.2 mV]",
                    y_reference=None,
                )
                st.plotly_chart(figure, width="stretch")
                st.dataframe(band_summary, width="stretch", hide_index=True)
                ui.download_frame(
                    band_summary,
                    "feedback_band_levels_filtered.csv",
                    "Download band levels (CSV)",
                )
    with tabs[2]:
        theme.section_title(
            "Reference vs measurement condition",
            "Difference of the median feedback-path levels (measurement − reference). "
            "The same hearing-aid microphone is used in both conditions.",
        )
        merged = frame.copy()
        pivot = merged.pivot_table(
            index=["family", "family_label", "frequency_hz"],
            columns="condition",
            values="level_db",
        ).reset_index()
        if {"Measurement", "Reference"}.issubset(pivot.columns):
            pivot["delta_db"] = pivot["Measurement"] - pivot["Reference"]
            delta = pivot.dropna(subset=["delta_db"])
            figure = plotting.curves_figure(
                delta,
                x="frequency_hz",
                y="delta_db",
                series="family",
                title=t("Feedback path difference (measurement − reference)"),
                y_title="Delta Hfb [dB]",
                y_reference=0.0,
            )
            st.plotly_chart(figure, width="stretch")
            delta_summary = delta.groupby(["family_label"], as_index=False)["delta_db"].agg(
                median_delta_db="median", n="count"
            )
            st.dataframe(delta_summary, width="stretch", hide_index=True)
            ui.download_frame(pivot, "feedback_condition_difference.csv", "Download comparison (CSV)")
        else:
            theme.info_panel(t("Select both probe conditions to compute the comparison overlay."))

    theme.section_title("Persisted E05 results")
    ui.result_summary_panel(result_for("E05"), code="E05", title=t("Acoustic Feedback"))
    theme.footnote(
        t(
            "The feedback path is the ratio of hearing-aid microphone pressure to the fixed receiver "
            "drive voltage. It is a device-level quantity and exists for every family and condition."
        )
    )

    from app.components import ai_analysis as ai

    ai.render_ai_analysis(
        "acoustic_feedback",
        context={
            "filters": {
                "conditions": [condition.label for condition in conditions],
                "families": list(families),
                "subjects": list(subjects),
            },
            "metrics": metrics,
            "tables": {
                "curves": frame,
                "band_summary": band_summary,
                "delta_summary": delta_summary,
            },
        },
        title=TITLE,
    )
