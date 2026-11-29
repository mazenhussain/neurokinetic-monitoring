# Data format

Contract between the Watch capture app, the dataset converters, training, and the on-phone model.

CSV columns: `time_s` (seconds from first sample), `gyro_x_deg_s`, `gyro_y_deg_s`, `gyro_z_deg_s` (degrees per second).

_TODO: sample rate, window length/stride, filtering, and normalization used by `src/pipeline/features.py`._
