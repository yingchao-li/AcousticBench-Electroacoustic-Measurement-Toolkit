# Limitations and scope

AcousticBench is an engineering research toolkit. This page states clearly what
it does **not** do and where the results must be interpreted with care. No
medical-device certification, clinical validation or regulatory approval is
claimed or implied.

## 1. Scope of the evidence

* **Secondary analysis of one open dataset.** The real-data results come from
  the 14-ear study of Denk, Hackenberg & Husstedt (2026); they are not a new
  clinical trial. Each participant contributed one ear, so conclusions are about
  this sample, not about the population of hearing-aid users.
* **No clinical validation.** Hearing thresholds, real-ear gains and probe
  effects are research measurements. They are not a substitute for
  audiological diagnosis, fitting verification or medical advice.
* **No device certification.** The toolkit does not implement IEC/ANSI
  conformance test procedures, calibration laboratories, uncertainty budgets or
  regulatory reporting.
* **Real vs. synthetic evidence are kept separate.** E01–E08 and E15–E16 use
  the real dataset; E09–E14 use synthetic signals with known ground truth.
  Synthetic accuracy validates *algorithms under stated conditions*; it does not
  validate the physical measurement chain.

## 2. Dataset-specific limitations

* **Structural invalidity is excluded by design.** The measurement-probe
  eardrum pressure in the reference condition and the reference-probe eardrum
  pressure for domes are physically meaningless (documented in `data.md`); they
  are masked out, never used as if valid. This reduces the sample available for
  some comparisons.
* **18 invalid transfer-function sessions** (3.06 %) and 19 invalid threshold
  sessions are excluded. Exclusion is complete-session; no partial imputation is
  performed.
* **Absolute loudspeaker-source scaling is inferred.** The stored loudspeaker
  levels are not normalised to 1 Pa free field; AcousticBench derives an in-situ
  free-field reference from the loosely hanging measurement probe. REOIG is
  scale-invariant, but REUG/REOG absolute values depend on this inference
  (validated by the expected ear-canal resonance shape, but still an inference).
* **Frequency range.** The excitation sweep covered 50 Hz–22.05 kHz. Bins below
  50 Hz are excluded; above ~8 kHz probe-tube standing waves and the 1.3 mm
  tube geometry increase uncertainty. High-frequency probe bias is visible in
  the data (≈ 3 dB at 8 kHz) and is reported.
* **Probe placement is not randomised/quantified.** The measurement probe
  insertion depth was controlled visually to ~3 mm from the eardrum; the
  reference probe was routed through an earmold bore. Residual placement
  variability is part of the observed intra-subject scatter and is not
  separately modelled.
* **Threshold quantisation.** Audiometric thresholds were obtained with a 1 dB
  step. Threshold-based PTPE estimates are therefore quantised and have coarser
  resolution than the transfer-function estimates; the ΔT ↔ ΔHha agreement is
  reported with this caveat.
* **Reinsertions are not fully independent.** Probe tubes stayed in place
  between reinsertions and the three reinsertions are technical repeats, not
  independent ears. Statistics treat the subject as the independent unit.

## 3. Statistical limitations

* **Small n.** 14 subjects; effect estimates have wide confidence intervals.
  Bootstrap CIs are reported instead of relying on p-values alone, but n = 14
  limits precision and the validity of asymptotic approximations.
* **Multiple comparisons.** Family-level tests are Holm-corrected; the
  correction family is declared in E08. Uncorrected exploratory quantities in
  other experiments are descriptive.
* **Repeated measures are collapsed.** Averaging three reinsertions per subject
  is simple and robust but discards within-subject information; mixed-effects
  models were not used.
* **Normality.** Paired differences are not always normal (Shapiro–Wilk in
  E08); Wilcoxon results are reported alongside t-tests.
* **No causal claim.** The probe-tube presence effect is an association with
  the probe condition in this experimental design, not a controlled causal
  experiment on the ear.

## 4. Synthetic-validation limitations

* **Reference conditions are narrow by design.** The preset targets
  (≤ 0.1 dB gain, ≤ 0.5 dB SNR, ≤ 0.1 pp THD, ≤ 0.5 dB FR MAE) are evaluated
  only under the explicitly documented reference conditions; wider-range results
  are reported separately and may exceed the targets. This is intentional and
  transparent.
* **Synthetic signals are idealised.** No transducer nonlinearity/compression
  in the gain/SNR/THD cases, no room acoustics, no head/ear-canal transfer
  functions, no probe-tube acoustics. The virtual hearing aid is a simplified
  feed-forward multiband compressor, not a commercial fitting formula.
* **Frequency-response scoring excludes deep stop bands** using a documented
  20 dB dynamic-range mask: a finite-dynamic-range measurement cannot resolve
  them, and scoring them would be misleading.
* **THD/SNR estimators are coherent-sampling-friendly.** The synthetic tones
  are integer-Hz and the cases are 4 s; pathological non-coherent or very short
  records were not exhaustively covered.

## 5. MATLAB and GUI status

* The MATLAB implementation was executed on R2026b Update 1: 71/71 Desktop
  tests passed and E15 passed 163/163 emitted comparisons. This does not prove
  compatibility with every declared MATLAB release; R2021b through R2026a were
  not available for a version matrix. See [`matlab_status.md`](matlab_status.md).
* GUI construction, six tabs, core controls and the real-data auto-load were
  verified in a Desktop session. Every interactive callback and the PNG/CSV
  save dialogs were not exhaustively exercised.
* No calibrated microphone, audio interface, hearing aid or other physical
  laboratory hardware was used; MATLAB evidence covers dataset and synthetic
  computation, not instrument validation.
* The Streamlit dashboard is smoke-tested page-by-page with Streamlit's
  `AppTest` harness in Chinese and English (`scripts/smoke_dashboard.py`), and
  the i18n layer and DeepSeek client are unit-tested. Interactive browser
  behaviour (widgets, downloads, layout) is the user's responsibility to verify.

## 6. Software limitations

* **Single-machine benchmark.** E16 timings are wall-clock medians on the build
  machine; they are a regression baseline, not real-time guarantees.
* **No GPU or deep learning** is used. One **optional** external AI API (DeepSeek)
  can generate narrative page interpretations on request; it is never part of a
  numerical analysis, is disabled without a key, and is described in section 6.1.
* **Report generation is not a controlled document system.** PDF/Excel/HTML
  reports are engineering exports; they are not signed, version-controlled
  quality records.
* **Python version.** Developed and tested on Python 3.12; the code targets
  ≥ 3.10 and CI runs 3.10–3.12. Very new NumPy/Pandas releases may change minor
  formatting/behaviour.
* **Data redistribution.** The raw dataset is not committed; users must fetch
  it (CC BY 4.0) and comply with the attribution requirements in
  [`DATA_LICENSE.md`](../DATA_LICENSE.md).

## 6.1 Optional AI interpretation (honest limits)

* **Opt-in and network-bound.** The "AI 解读本页" panel only runs after the user
  presses its button. It requires a DeepSeek API key (`DEEPSEEK_API_KEY` in
  `.env`), outbound network access and the `requests` package. Without a key the
  panel explains how to configure it; every other feature keeps working offline.
* **The output is a narrative, not a result.** It is generated by a large
  language model from a *summary* of the page (filters, metrics, table heads and
  aggregates). It can be wrong, may overstate what the data support and must be
  checked against the page's own tables and the documentation. It is not used as
  an input to any experiment, statistic or report.
* **What is sent.** Only the summary described above (capped at ~14 k
  characters); raw `Data.mat` arrays and files are never uploaded. Aggregated
  measurement values remain study data, so users subject to data-governance
  rules should treat the feature accordingly.
* **No clinical or regulatory conclusions.** The system prompt forbids clinical
  and regulatory claims, but this is a prompt-level guard, not a guarantee.
* **Key handling.** The key lives in a git-ignored `.env` file (or the process
  environment); it is never written to logs or reports. A legacy `api.py`
  fallback is still parsed for backwards compatibility but is not the
  recommended location. Rotate the key if it was ever committed or shared.
* **Cost and latency.** Each request consumes DeepSeek tokens and typically
  takes a few seconds; results are cached per page and context hash so reruns
  are free.

## 7. What would be needed for a stronger claim

1. Verify the MATLAB implementation against the declared release range
   (R2021b–R2026a), not only the R2026b installation used here.
2. Multi-centre, larger-N measurements with randomised probe placement and
   independent probe calibration to quantify probe bias separately.
3. A metrology-grade uncertainty budget for the measurement chain (calibration,
   probe depth, tube acoustics, temperature).
4. Validation against a reference coupler / ear simulator and against clinical
   real-ear measurement systems.
5. Pre-registered statistical analysis for confirmatory claims.
