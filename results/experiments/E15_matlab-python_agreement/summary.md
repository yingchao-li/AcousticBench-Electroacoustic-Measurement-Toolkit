# E15 — MATLAB-Python Agreement

**Status:** `completed`  
**Runtime:** 19.41 s
**Seed:** 20260422

## Metrics

| metric | value |
| --- | --- |
| `matlab_available` | True |
| `matlab_executable` | /Applications/MATLAB_R2026b.app/bin/matlab |
| `matlab_status` | executed |
| `matlab_error` | None |
| `port_agreement_passed` | True |
| `port_n_comparisons` | 6 |
| `matlab_agreement_passed` | True |
| `matlab_n_comparisons` | 7 |
| `matlab_matched_test_ids` | 163 |
| `expected_test_ids` | 167 |
| `matlab_inputs_mat` | /Users/ingchaolee/PycharmProjects/wsa-interview/AcousticBench/results/validation/matlab_inputs.mat |
| `matlab_reference_csv` | /Users/ingchaolee/PycharmProjects/wsa-interview/AcousticBench/results/validation/matlab_reference.csv |
| `matlab_comparison_csv` | /Users/ingchaolee/PycharmProjects/wsa-interview/AcousticBench/results/validation/matlab_comparison_details.csv |
| `matlab_log` | /Users/ingchaolee/PycharmProjects/wsa-interview/AcousticBench/results/validation/matlab_execution.log |
| `verification_statement` | Real MATLAB execution completed and MATLAB-vs-Python agreement passed. |

## Summary

The production Python implementation and an independently written MATLAB-transcribed Python port agree to numerical precision on real data (band levels, REOIG, PTPE) and on synthetic gain/SNR/THD signals. A real MATLAB process (/Applications/MATLAB_R2026b.app/bin/matlab) executed `matlab/run_cross_language_export.m`. Its output was compared with Python on 163 rows; all configured tolerances passed.

## Tables

### `port_comparisons` (6 rows)

| name                             | unit   |   n |   max_abs_diff |   median_abs_diff |   tolerance | passed   |   max_rel_diff |   median_rel_diff |
|:---------------------------------|:-------|----:|---------------:|------------------:|------------:|:---------|---------------:|------------------:|
| hha_band_db (port vs production) | dB     |  36 |    0           |       0           |        0.01 | True     |    0           |       0           |
| reoig_db (port vs production)    | dB     |  63 |    5.32907e-15 |       1.77636e-15 |        0.01 | True     |    1.68964e-13 |       4.15958e-16 |
| ptpe_hha_db (port vs production) | dB     |  36 |    1.09912e-14 |       2.52576e-15 |        0.01 | True     |    6.47403e-13 |       5.70555e-15 |
| gain_db (port vs production)     | dB     |   7 |    2.66454e-15 |       0           |        0.01 | True     |    6.43717e-16 |       0           |
| snr_db (port vs production)      | dB     |   7 |    0.00851507  |       0.00231599  |        0.05 | True     |    0.00173864  |       0.000135613 |
| thd_percent (port vs production) | pp     |   7 |    1.45661e-12 |       8.52651e-14 |        0.01 | True     |    1.86547e-13 |       2.09726e-14 |

### `matlab_comparisons` (7 rows)

| name                           | unit   |   n |   max_abs_diff |   median_abs_diff |   tolerance | passed   |   max_rel_diff |   median_rel_diff |
|:-------------------------------|:-------|----:|---------------:|------------------:|------------:|:---------|---------------:|------------------:|
| delta_t_db (MATLAB vs Python)  | dB     |   7 |    0           |       0           |        0.01 | True     |    0           |       0           |
| gain_db (MATLAB vs Python)     | dB     |   7 |    2.66454e-15 |       1.33227e-15 |        0.01 | True     |    6.43717e-16 |       3.03551e-16 |
| hha_band_db (MATLAB vs Python) | dB     |  36 |    1.42109e-14 |       0           |        0.01 | True     |    1.90787e-16 |       0           |
| ptpe_hha_db (MATLAB vs Python) | dB     |  36 |    2.13163e-14 |       0           |        0.01 | True     |    2.15569e-12 |       0           |
| reoig_db (MATLAB vs Python)    | dB     |  63 |    1.77636e-14 |       0           |        0.01 | True     |    2.22963e-13 |       0           |
| snr_db (MATLAB vs Python)      | dB     |   7 |    0.00846628  |       0.00231409  |        0.05 | True     |    0.00172868  |       0.000135502 |
| thd_percent (MATLAB vs Python) | %      |   7 |    1.45217e-12 |       8.9706e-14  |        0.01 | True     |    1.85978e-13 |       2.20649e-14 |

### `expected_dataset_values` (142 rows)

| test_id          | quantity    | unit   |   expected_python |
|:-----------------|:------------|:-------|------------------:|
| hha_band:2:63    | hha_band_db | dB     |           48.1212 |
| hha_band:2:125   | hha_band_db | dB     |           58.5992 |
| hha_band:2:250   | hha_band_db | dB     |           69.0371 |
| hha_band:2:500   | hha_band_db | dB     |           74.8429 |
| hha_band:2:1000  | hha_band_db | dB     |           79.0422 |
| hha_band:2:2000  | hha_band_db | dB     |           87.813  |
| hha_band:2:4000  | hha_band_db | dB     |           83.148  |
| hha_band:2:8000  | hha_band_db | dB     |           72.7304 |
| hha_band:2:16000 | hha_band_db | dB     |           53.7277 |
| hha_band:4:63    | hha_band_db | dB     |           32.758  |
| hha_band:4:125   | hha_band_db | dB     |           48.1112 |
| hha_band:4:250   | hha_band_db | dB     |           62.3732 |

## Artefacts

- tables: `port_comparisons.csv`, `matlab_comparisons.csv`, `expected_dataset_values.csv`
- figures: `port_agreement.png`, `matlab_agreement.png`

## Data provenance

```json
{
  "dataset_path": "Data.mat",
  "sha256": "45cf5eeb83c659489a6dc981a59ae4fe045f2df2bbe6ebb084139dc3d5333e48",
  "mat_format": "v5",
  "n_frequencies": 2049,
  "n_subjects": 14,
  "n_reinsertions": 3,
  "n_devices": 14,
  "invalid_policy": "exclude"
}
```
