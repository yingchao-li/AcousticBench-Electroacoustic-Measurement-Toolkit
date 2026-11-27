# MATLAB verification status

Status: **EXECUTED AND NUMERICALLY VERIFIED on MATLAB R2026b Update 1**.

This record contains only outcomes observed on 2026-11-18 on macOS Apple
Silicon. The MATLAB implementation, `matlab.unittest` suite, E15 export and
programmatic GUI were executed with the real local MATLAB installation; no
Python-transcribed substitute is counted as MATLAB evidence.

## Environment

| Item | Verified value |
| --- | --- |
| Executable | `/Applications/MATLAB_R2026b.app/bin/matlab` (`matlab` was not on `PATH`) |
| Version | `26.2.0.3433840 (R2026b) Update 1` |
| Architecture | `maca64` (Apple Silicon) |
| Licence shown at runtime | Trial licence |
| Installed products | MATLAB 26.2; Audio Toolbox 26.2; DSP System Toolbox 26.2; Signal Processing Toolbox 26.2; Statistics and Machine Learning Toolbox 26.2; MATLAB Copilot 26.2 |
| Toolkit dependency policy | The AcousticBench MATLAB implementation remains base-MATLAB-only; the installed toolboxes are not required by its APIs |
| Dataset | `Data.mat`, MATLAB v5, 86.1 MiB, 2,049 frequency bins, 14 device codes, 14 subjects, 3 reinsertions |

Discovery and version command:

```bash
command -v matlab
/Applications/MATLAB_R2026b.app/bin/matlab -batch \
  "fprintf('version=%s\\narch=%s\\n', version, computer); ver"
```

`command -v matlab` returned no path; the application-bundle executable above
ran successfully.

## Unit-test results

### Noninteractive `-batch` run

Exact command from the repository root:

```bash
/Applications/MATLAB_R2026b.app/bin/matlab \
  -logfile results/validation/matlab_runtime/final_unit_tests.log \
  -batch "addpath(genpath('matlab')); \
          run_all_tests('results/validation/matlab_runtime/final_unit_tests')"
```

Verified result: **67 passed, 0 failed, 4 incomplete**. The four incomplete
tests are exactly the four `testGuiConstruction` methods, filtered by their
documented `usejava('desktop')` assumption because `-batch` reports no desktop
session. Every DSP, measurement, synthetic, validity and real-`Data.mat` test
passed.

### MATLAB Desktop run

The same suite was run from a real MATLAB Desktop session after launching
`AcousticBenchGUI`:

```matlab
addpath(genpath('matlab'));
desktopResults = run_all_tests( ...
    'results/validation/matlab_runtime/desktop_unit_tests_final');
```

Verified result: **71 passed, 0 failed, 0 incomplete** in 3.96 s. This run
executed all four GUI construction tests in addition to the 67 non-GUI tests.
The machine-readable text logs are:

- `results/validation/matlab_runtime/final_unit_tests/acousticbench_matlab_tests.txt`
- `results/validation/matlab_runtime/desktop_unit_tests_final/acousticbench_matlab_tests.txt`

Representative analytic and measurement checks that passed include:

- FFT amplitude: a coherent 1 kHz sine with amplitude 1.5 is recovered to
  `1e-6`; Hann-window amplitude scaling is checked separately.
- SNR: 20 dB tone-plus-noise within 0.6 dB and reference-based 10 dB within
  `1e-6` dB.
- THD: a 3% second harmonic is recovered within `1e-6` percentage points;
  THD+N has its own known-signal check.
- Frequency response: known FIR response, IIR cut-off response and a
  cross-spectral FIR estimate (maximum magnitude error below 1 dB and phase
  error below 10 degrees).
- Acoustic routines: analytic Hha/REOIG/PTPE/threshold fixtures, 142-row E15
  reference contract, real-data Hha plausibility and real-data PTPE signs.

## E15 real MATLAB-Python comparison

The Python E15 runner regenerated the real input contract, invoked the
application-bundle MATLAB executable with `-batch`, and MATLAB wrote
`results/validation/matlab_reference.csv`.

Reproduction command:

```bash
PYTHONPATH=src .venv/bin/python -m acousticbench.cli validate \
  --output results/validation --json
```

The MATLAB subprocess executed:

```bash
/Applications/MATLAB_R2026b.app/bin/matlab -batch \
  "cd('/absolute/path/to/AcousticBench'); \
   run('matlab/run_cross_language_export.m');"
```

Verified contract counts:

- Python expected table: 167 rows.
- MATLAB input: 25 deterministic synthetic signals (7 gain, 7 SNR, 7 THD,
  4 frequency-response) plus the real dataset.
- MATLAB output: 163 rows = 142 real-dataset rows + 21 synthetic metric rows.
- Matched comparisons: **163/163 passed**.
- The four unmatched rows are `fr_mae_db` placeholders. They contain no
  analytic expected response in the input contract and are intentionally
  omitted by `run_cross_language_export.m`; they are not failed comparisons.

| Quantity | n | Max absolute difference | Max relative difference | Absolute tolerance | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| `delta_t_db` | 7 | 0 dB | 0 | 0.01 dB | PASS |
| `gain_db` | 7 | 2.665e-15 dB | 6.437e-16 | 0.01 dB | PASS |
| `hha_band_db` | 36 | 1.421e-14 dB | 1.908e-16 | 0.01 dB | PASS |
| `ptpe_hha_db` | 36 | 2.132e-14 dB | 2.156e-12 | 0.01 dB | PASS |
| `reoig_db` | 63 | 1.776e-14 dB | 2.230e-13 | 0.01 dB | PASS |
| `snr_db` | 7 | 0.008466 dB | 0.001729 | 0.05 dB | PASS |
| `thd_percent` | 7 | 1.452e-12 percentage points | 1.860e-13 | 0.01 percentage points | PASS |

Pass/fail uses the configured absolute tolerances. Relative difference is a
diagnostic calculated as `abs(actual - expected) / max(abs(expected), eps)`;
it is not used for acceptance because relative error of a dB value near zero
is not physically meaningful.

Persisted evidence:

- `results/validation/matlab_execution.log` — exact MATLAB command and stdout.
- `results/validation/matlab_reference.csv` — real MATLAB output.
- `results/validation/matlab_comparison_details.csv` — 163 row-level expected,
  actual, absolute error, relative error, tolerance and pass/fail values.
- `results/validation/cross_language_report.json` — aggregate E15 status and
  quantity-level maxima.
- `results/validation/matlab_runtime/e15_validation_final.log` — CLI report.

## GUI verification

The MATLAB Desktop was launched and `AcousticBenchGUI` was constructed with a
real graphical session. The visible window title was
`AcousticBench - MATLAB GUI`; the six tabs were present, and the Data Explorer
reported `Loaded Data.mat: 14 devices x 14 subjects x 3 reinsertions`. The four
desktop GUI tests then passed.

This verifies construction, tab/control presence, the 98-row Validation table
and automatic loading of the real dataset. It does **not** claim exhaustive
manual testing of every callback or the PNG/CSV save dialogs. A short manual
check for a release remains: open every tab, draw one plot per tab, export one
PNG and one CSV, then reopen the saved files.

Launch command:

```bash
open -na /Applications/MATLAB_R2026b.app --args -r \
  "cd('/absolute/path/to/AcousticBench'); \
   addpath(genpath('matlab')); app = AcousticBenchGUI;"
```

## Runtime defects found and fixed

Real execution exposed issues that static review did not prove away:

- invalid MATLAB syntax `1 << 20` in `loadData`;
- trailing-dimension assignment in `bandLevels`;
- reversed `betaincinv` arguments in `pairedTTest`;
- shape preservation and an incorrect example expectation in
  `holmBonferroni`;
- zero-phase SOS/transfer-function filtering applied the separate gain once
  even though the filter is traversed twice (`g^2` is required);
- GUI function-result cell indexing that R2026b cannot parse;
- R2026b `OnOffSwitchState` versus legacy char representation in one GUI test;
- two incorrect test expectations (Cohen's dz and symmetric Hann sum);
- real-data test assumptions about condition-selected device columns and
  out-of-band plausibility;
- the test runner counted a failure again as incomplete;
- the Python MATLAB launcher only searched `PATH` and did not bind custom E15
  input/output paths to the MATLAB subprocess.

Assertions and expected numerical baselines were changed only where the prior
expectation was mathematically or API-wise incorrect; algorithm tolerances were
not weakened to obtain a pass.

## Remaining limitations

- R2021b is the declared minimum, but this execution validates R2026b Update 1
  only; older releases were not available for a compatibility matrix.
- No real-time audio interface, calibrated microphone, hearing aid or other
  laboratory hardware was used. Dataset routines and synthetic DSP were
  validated; this is not physical-instrument validation.
- GUI export dialogs and every interactive callback still need the short
  manual release check described above.
- The synthetic frequency-response placeholders are intentionally outside the
  present E15 CSV contract; frequency-response implementation itself is
  covered by MATLAB unit tests rather than those four E15 rows.
