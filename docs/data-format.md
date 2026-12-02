# Data format

Contract between the Watch capture app, the dataset converters, training, and the on-phone model.

CSV columns: `time_s` (seconds from first sample), `gyro_x_deg_s`, `gyro_y_deg_s`, `gyro_z_deg_s` (degrees per second).

_TODO: sample rate, window length/stride, filtering, and normalization used by `src/pipeline/features.py`._

## Analysis result

`POST /complete/{session}` with a recording CSV returns `200` and this JSON (`src/live/analyze.py`), or `400` with `{"error": ...}`:

| Field | Meaning |
|---|---|
| `duration_s` | First to last sample |
| `rate_hz` | Delivered sample rate |
| `analysed_s` | Time covered by valid windows (2 s per window) |
| `tremor_s` | Time the detector reports tremor (2 s per window) |
| `tremor_fraction` | `tremor_s / analysed_s` |
| `episodes` | `[start_s, end_s]` of each tremor run, from the first sample |
| `model` | First 12 characters of the model file's sha256 |

The Watch's samples are interpolated onto the 100 Hz grid within each stretch that has no gap over 50 ms. Windows that span a longer gap are invalid and never count as tremor.
