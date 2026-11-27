"""Per-page "AI explanation" panel powered by the DeepSeek API.

Every dashboard page ends with :func:`render_ai_analysis`, which renders a
button.  When clicked, the panel sends a compact summary of what the page is
currently showing (filters, metrics, table heads) to the DeepSeek chat model and
displays a Markdown narrative answering:

1. what this page analyses (physical/statistical meaning),
2. what the current results imply,
3. which limitations and caveats apply,
4. a one-sentence conclusion.

Safety and honesty
------------------
* The API key is resolved from the environment / ``.env`` (never hard-coded);
  when it is missing the panel explains how to configure it and the rest of the
  dashboard keeps working.
* Nothing is sent unless the user presses the button, and the transmitted
  payload is a *summary* (truncated table heads and aggregates), not raw data
  files.
* The output is an interpretive narrative, **not** a validated result: the
  panel states this explicitly and the toolkit's own analysis never depends on
  it.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Mapping

import numpy as np
import pandas as pd
import streamlit as st

from acousticbench.ai import DeepSeekError, chat_completion, load_settings
from app.components.theme import error_panel, footnote, info_panel, warning_panel
from app.i18n import get_language, t

__all__ = [
    "PAGE_ROLES",
    "render_ai_analysis",
    "summarize_context",
]

#: One-line role of each page, shown to the model so the interpretation is
#: grounded in what the page actually computes.  Keep in sync with the pages.
PAGE_ROLES: dict[str, dict[str, str]] = {
    "data_explorer": {
        "zh": (
            "数据集探查：公开数据集的来源与 SHA-256 指纹、数据质量审计、测量 NaN 与结构有效性掩码，"
            "以及按条件/系列/受试者/设备筛选后的频响曲线与原始数值。"
        ),
        "en": (
            "Dataset exploration: provenance and SHA-256 fingerprint, data-quality audit, "
            "measured-NaN and structural-validity masks, and filtered response curves and "
            "raw values by condition/family/subject/device."
        ),
    },
    "frequency_response": {
        "zh": (
            "频率响应：Hha（助听器受话器到耳膜的传递函数）等容器的频响曲线、频带电平、"
            "设备/系列比较，以及自由场参考、REUG/REOG/REOIG 等派生量。"
        ),
        "en": (
            "Frequency response: Hha (hearing-aid driver to eardrum transfer function) and related "
            "containers, band levels, device/family comparisons, and derived free-field, REUG, REOG "
            "and REOIG quantities."
        ),
    },
    "acoustic_feedback": {
        "zh": (
            "声反馈：Hfb 反馈路径传递函数、反馈余量、耳件/耦合方式对反馈路径的影响，"
            "以及与反馈风险相关的设备比较。"
        ),
        "en": (
            "Acoustic feedback: Hfb feedback-path transfer function, feedback margin, the effect of "
            "earpiece/coupling on the feedback path, and device comparisons relevant to feedback risk."
        ),
    },
    "repeatability": {
        "zh": (
            "重复性：同一受试者重复插入的测量重复性（重复间标准差、重复性系数 RC、"
            "ICC 组内相关系数、按频率/频带的分布）。"
        ),
        "en": (
            "Repeatability: reinsertion measurement repeatability (between-reinsertion SD, "
            "repeatability coefficient RC, ICC intraclass correlation, distribution by frequency "
            "and band)."
        ),
    },
    "hearing_threshold": {
        "zh": (
            "听力阈值：各频率的助听器听阈（dBV）、阈值与 Hha 的关系、阈值偏移，"
            "以及探头管存在对阈值/耦合的影响。"
        ),
        "en": (
            "Hearing threshold: hearing-aid thresholds per frequency (dBV), their relationship to "
            "Hha, threshold shifts, and the effect of probe-tube presence on threshold/coupling."
        ),
    },
    "statistical_analysis": {
        "zh": (
            "统计分析：受试者层面的配对检验、效应量、bootstrap 置信区间、多重比较校正"
            "（Holm/BH）与 ICC 可靠性。"
        ),
        "en": (
            "Statistical analysis: subject-level paired tests, effect sizes, bootstrap confidence "
            "intervals, multiple-comparison correction (Holm/BH) and ICC reliability."
        ),
    },
    "signal_laboratory": {
        "zh": (
            "信号实验室：合成信号的 DSP 分析（FFT/STFT/PSD、滤波器设计、增益、SNR、THD、THD+N）"
            "以及虚拟助听器压缩与故障注入的交互实验。"
        ),
        "en": (
            "Signal laboratory: DSP analysis of synthetic signals (FFT/STFT/PSD, filter design, "
            "gain, SNR, THD, THD+N) and interactive virtual-hearing-aid compression and fault "
            "injection experiments."
        ),
    },
    "validation": {
        "zh": (
            "验证：合成案例的目标符合性、MATLAB–Python 跨语言一致性、实验完成状态与容差判定。"
        ),
        "en": (
            "Validation: synthetic-case target compliance, MATLAB–Python cross-language agreement, "
            "experiment completion status and tolerance decisions."
        ),
    },
    "report_center": {
        "zh": (
            "报告中心：从已保存结果生成 PDF/Excel/HTML 工程报告，展示报告清单、"
            "内容摘要与下载入口。"
        ),
        "en": (
            "Report center: PDF/Excel/HTML engineering reports generated from saved results, "
            "including the report inventory, content summary and downloads."
        ),
    },
}

_SESSION_PREFIX = "acb_ai_"
_MAX_CONTEXT_CHARS = 14000
_MAX_TABLE_ROWS = 8
_MAX_STRING = 500
_MAX_DEPTH = 4

_SYSTEM_PROMPTS = {
    "zh": (
        "你是 AcousticBench 的测量科学与数据分析助手。AcousticBench 是一个助听器真耳测量、"
        "电声验证与统计报告工具包，强调「不插补、显式有效性、受试者层面统计、诚实记录局限」。\n"
        "用户正在查看仪表盘的某一页，下面给出该页面的角色、当前筛选条件和已经算出的指标/表格摘要。\n\n"
        "要求：\n"
        "1. 只依据提供的上下文作答，不要编造上下文中不存在的数值或结论；上下文不足时明确说明。\n"
        "2. 用中文 Markdown 回答，固定四个小节：\n"
        "   **这一页在分析什么** — 用 2–3 句解释指标/方法的物理或统计含义；\n"
        "   **当前结果说明什么** — 引用具体数值，给出方向性判断（不要只罗列数字）；\n"
        "   **需要注意的局限** — 2–3 条测量、统计或解释上的注意事项；\n"
        "   **一句话结论** — 用一句可直接引用的话总结。\n"
        "3. 术语要准确（如 Hha、REUG、REOIG、PTPE、ICC、Holm 校正），单位要保留。\n"
        "4. 不要声称做过本页面没有做的分析，也不要给出临床或监管结论。"
    ),
    "en": (
        "You are the measurement-science and data-analysis assistant of AcousticBench, an "
        "electroacoustic measurement, validation and reporting toolkit for hearing-aid real-ear "
        "measurements. Its principles are: never impute, make validity explicit, analyse at the "
        "subject level, and state limitations honestly.\n"
        "The user is viewing one dashboard page. You receive the page's role, the current filters "
        "and a summary of the metrics/tables already computed.\n\n"
        "Requirements:\n"
        "1. Answer only from the supplied context; never invent numbers or conclusions. If the "
        "context is insufficient, say so explicitly.\n"
        "2. Answer in English Markdown with exactly four sections:\n"
        "   **What this page analyses** — 2-3 sentences on the physical or statistical meaning;\n"
        "   **What the current results imply** — cite specific numbers and state directional "
        "findings rather than listing values;\n"
        "   **Limitations to keep in mind** — 2-3 measurement, statistical or interpretive caveats;\n"
        "   **One-sentence conclusion** — a directly quotable summary.\n"
        "3. Keep terminology accurate (Hha, REUG, REOIG, PTPE, ICC, Holm correction) and preserve "
        "units.\n"
        "4. Do not claim analyses the page did not perform, and do not give clinical or regulatory "
        "conclusions."
    ),
}

_USER_PROMPT = {
    "zh": "页面角色：{role}\n\n页面标题：{title}\n\n当前筛选条件与结果摘要（JSON）：\n```json\n{context}\n```",
    "en": "Page role: {role}\n\nPage title: {title}\n\nCurrent filters and result summary (JSON):\n```json\n{context}\n```",
}


# ---------------------------------------------------------------------------
# Context summarisation
# ---------------------------------------------------------------------------
def _mask(value: Any) -> Any:
    """Make a scalar value JSON-safe."""
    if value is None:
        return None
    if isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return "NaN"
        return round(value, 6)
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return _mask(float(value))
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        return str(value)
    return str(value)[:_MAX_STRING]


def _summarise_series(series: pd.Series) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "name": str(series.name) if series.name is not None else "",
        "length": int(series.size),
        "dtype": str(series.dtype),
        "n_missing": int(series.isna().sum()),
    }
    numeric = pd.api.types.is_numeric_dtype(series)
    if numeric and series.notna().any():
        valid = series.dropna()
        summary["stats"] = {
            "min": _mask(float(valid.min())),
            "max": _mask(float(valid.max())),
            "mean": _mask(float(valid.mean())),
            "median": _mask(float(valid.median())),
        }
    else:
        summary["head"] = [_mask(value) for value in series.head(_MAX_TABLE_ROWS).tolist()]
    return summary


def _summarise_frame(frame: pd.DataFrame) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "rows": int(len(frame)),
        "columns": [str(column) for column in frame.columns][:40],
        "n_missing_values": int(frame.isna().sum().sum()),
    }
    if frame.empty:
        return summary
    head = frame.head(_MAX_TABLE_ROWS)
    records: list[dict[str, Any]] = []
    for _, row in head.iterrows():
        records.append({str(column): _mask(value) for column, value in row.items()})
    summary["head"] = records
    numeric = frame.select_dtypes(include="number")
    if not numeric.empty:
        stats: dict[str, Any] = {}
        for column in list(numeric.columns)[:12]:
            valid = numeric[column].dropna()
            if valid.empty:
                continue
            stats[str(column)] = {
                "min": _mask(float(valid.min())),
                "max": _mask(float(valid.max())),
                "mean": _mask(float(valid.mean())),
                "median": _mask(float(valid.median())),
            }
        if stats:
            summary["numeric_stats"] = stats
    return summary


def _summarise_array(array: np.ndarray) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "shape": list(array.shape),
        "dtype": str(array.dtype),
        "n_missing": int(np.isnan(array).sum()) if np.issubdtype(array.dtype, np.number) else 0,
    }
    if np.issubdtype(array.dtype, np.number):
        finite = np.asarray(array, dtype=float)
        finite = finite[np.isfinite(finite)]
        if finite.size:
            summary["stats"] = {
                "min": _mask(float(finite.min())),
                "max": _mask(float(finite.max())),
                "mean": _mask(float(finite.mean())),
                "median": _mask(float(np.median(finite))),
            }
    return summary


def _summarise_value(value: Any, depth: int = 0) -> Any:
    if depth > _MAX_DEPTH:
        return "…"
    if isinstance(value, pd.DataFrame):
        return _summarise_frame(value)
    if isinstance(value, pd.Series):
        return _summarise_series(value)
    if isinstance(value, np.ndarray):
        return _summarise_array(value)
    if isinstance(value, Mapping):
        return {
            str(key): _summarise_value(item, depth + 1)
            for key, item in list(value.items())[:40]
        }
    if isinstance(value, (list, tuple, set)):
        items = list(value)
        return [_summarise_value(item, depth + 1) for item in items[:20]]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        try:
            return _summarise_value(dataclasses.asdict(value), depth + 1)
        except (TypeError, ValueError):  # pragma: no cover - defensive
            pass
    if isinstance(value, np.generic):
        return _mask(value.item())
    if isinstance(value, str):
        return value[:_MAX_STRING]
    return _mask(value)


def summarize_context(context: Any, *, max_chars: int = _MAX_CONTEXT_CHARS) -> str:
    """Return a compact, JSON-safe textual summary of a page context.

    DataFrames/Series/arrays are reduced to shapes, columns, numeric aggregates
    and the first few rows; strings are truncated; the result is capped at
    ``max_chars`` so the API payload stays small.
    """
    payload = _summarise_value(context if context is not None else {})
    text = json.dumps(payload, ensure_ascii=False, indent=1, default=_mask)
    if len(text) > max_chars:
        text = text[:max_chars] + "\n" + t("… (context truncated)")
    return text


def _context_hash(context_text: str) -> str:
    return hashlib.sha1(context_text.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
def _format_usage(cached: Mapping[str, Any]) -> str:
    return t(
        "Model {model} · {prompt} prompt / {completion} completion tokens "
        "({reasoning} reasoning) · {latency:.1f} s",
        model=cached.get("model", "?"),
        prompt=int(cached.get("prompt_tokens") or 0),
        completion=int(cached.get("completion_tokens") or 0),
        reasoning=int(cached.get("reasoning_tokens") or 0),
        latency=float(cached.get("latency_s") or 0.0),
    )


def render_ai_analysis(
    page_key: str,
    context: Any = None,
    *,
    title: str | None = None,
    description: str | None = None,
) -> None:
    """Render the DeepSeek analysis panel for one dashboard page.

    Parameters
    ----------
    page_key:
        One of the keys in :data:`PAGE_ROLES` (also used for the session-state
        cache key).
    context:
        JSON-serialisable summary of what the page currently shows.  Nested
        mappings, DataFrames, Series and NumPy arrays are summarised
        automatically.
    title:
        Page title shown to the model; defaults to the translated page name.
    description:
        Optional short caption shown above the button.
    """
    language = get_language()
    role = PAGE_ROLES.get(page_key, {}).get(language) or PAGE_ROLES.get(page_key, {}).get("zh", "")
    settings = load_settings()
    page_title = title or PAGE_ROLES.get(page_key, {}).get(language, page_key)

    with st.container(border=True):
        st.markdown(f"#### {t('AI page analysis')}")
        st.caption(
            description
            or t(
                "Ask DeepSeek to explain what this page analyses and what the current results imply. "
                "Only a summary of the filters, metrics and table heads is sent."
            )
        )

        if not settings.configured:
            warning_panel(
                t(
                    "No DeepSeek API key is configured, so the AI analysis is disabled. "
                    "Set <code>DEEPSEEK_API_KEY</code> in a repository-root <code>.env</code> file "
                    "(see <code>.env.example</code>) and reload the dashboard. "
                    "All other dashboard features work without it."
                ),
                title=t("AI analysis is not configured"),
            )
            return

        context_text = summarize_context(context)
        digest = _context_hash(context_text)
        state_key = f"{_SESSION_PREFIX}{page_key}"
        cached = st.session_state.get(state_key)
        cached_for_current = (
            isinstance(cached, Mapping) and cached.get("context_hash") == digest
        )

        button_label = (
            t("Re-analyze this page with DeepSeek")
            if cached_for_current
            else t("Analyze this page with DeepSeek")
        )
        clicked = st.button(
            button_label,
            key=f"acb_ai_button_{page_key}",
            type="primary",
            help=t("Sends a summary of the current page to the DeepSeek API."),
        )
        if clicked:
            with st.spinner(t("DeepSeek is analysing the page; this usually takes a few seconds ...")):
                try:
                    reply = chat_completion(
                        [
                            {"role": "system", "content": _SYSTEM_PROMPTS[language]},
                            {
                                "role": "user",
                                "content": _USER_PROMPT[language].format(
                                    role=role,
                                    title=page_title,
                                    context=context_text,
                                ),
                            },
                        ],
                        settings=settings,
                    )
                except DeepSeekError as exc:
                    error_panel(str(exc), title=t("AI analysis failed"))
                    cached = None
                    st.session_state.pop(state_key, None)
                else:
                    cached = {
                        "context_hash": digest,
                        "markdown": reply.content,
                        "model": reply.model,
                        "prompt_tokens": reply.prompt_tokens,
                        "completion_tokens": reply.completion_tokens,
                        "reasoning_tokens": reply.reasoning_tokens,
                        "latency_s": reply.latency_s,
                        "language": language,
                    }
                    st.session_state[state_key] = cached
                    cached_for_current = True

        if cached_for_current and isinstance(cached, Mapping):
            st.markdown(str(cached.get("markdown", "")))
            footnote(_format_usage(cached))
            footnote(
                t(
                    "AI output is an interpretive narrative, not a validated analysis result. "
                    "Check every number against this page's tables and the documentation."
                )
            )
        elif isinstance(cached, Mapping):
            info_panel(
                t(
                    "The page data changed since the last AI analysis. Run it again to analyse "
                    "the current data."
                )
            )
