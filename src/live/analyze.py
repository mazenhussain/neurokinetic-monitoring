"""Analyse one Watch recording with a frozen tremor detector.

    python analyze.py recording.csv [--model data/models/candidate_c_band_run3.joblib]

Prints the result as JSON: the same result the server returns to the phone.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys

import joblib
import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "src", "pipeline"))
sys.path.insert(0, os.path.join(ROOT, "src", "model"))
import features as ft  # noqa: E402
from candidate_c import Detector  # noqa: E402

DEFAULT_MODEL = os.path.join(ROOT, "data", "models", "candidate_c_band_run3.joblib")
GYRO = ["gyro_x_deg_s", "gyro_y_deg_s", "gyro_z_deg_s"]


def load_detector(path: str = DEFAULT_MODEL) -> tuple[Detector, str]:
    """The detector and the first 12 characters of its file's sha256."""
    with open(path, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()[:12]
    return joblib.load(path), digest


def to_grid(t: np.ndarray, gyro: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Interpolate the Watch's irregular samples onto the 100 Hz grid.

    Each stretch without a gap over MAX_GAP_S is interpolated on its own, so real gaps stay
    in the time axis and the windows across them are marked invalid.
    """
    breaks = np.flatnonzero(np.diff(t) > ft.MAX_GAP_S) + 1
    times, values = [], []
    for a, b in zip([0, *breaks], [*breaks, len(t)]):
        grid = t[a] + np.arange(int((t[b - 1] - t[a]) * ft.FS + 1e-6) + 1) / ft.FS
        times.append(grid)
        values.append(np.column_stack([np.interp(grid, t[a:b], gyro[a:b, i]) for i in range(gyro.shape[1])]))
    return np.concatenate(times), np.concatenate(values)


def analyze(recording: pd.DataFrame, detector: Detector, model: str = "") -> dict:
    """Tremor time and episodes of one recording (columns time_s and the three gyro axes)."""
    recording = recording.sort_values("time_s").drop_duplicates("time_s")
    raw_t = recording["time_s"].to_numpy(float)
    t, gyro = to_grid(raw_t, recording[GYRO].to_numpy(float))
    if len(t) < ft.WINDOW:
        raise ValueError("recording is shorter than one 4 s window")

    table = ft.signal_table(t, gyro)
    tremor = detector.detect(table)
    edges = np.diff(np.concatenate([[0], tremor.astype(int), [0]]))
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1) - 1
    step_s, window_s = ft.STEP / ft.FS, ft.WINDOW / ft.FS
    analysed_s = table["valid"].sum() * step_s
    tremor_s = tremor.sum() * step_s
    duration_s = raw_t[-1] - raw_t[0]
    return {
        "duration_s": round(float(duration_s), 2),
        "rate_hz": round((len(raw_t) - 1) / duration_s, 1),
        "analysed_s": float(analysed_s),
        "tremor_s": float(tremor_s),
        "tremor_fraction": round(tremor_s / analysed_s, 4) if analysed_s else 0.0,
        "episodes": [[float(table["t_s"][s]), float(table["t_s"][e] + window_s)] for s, e in zip(starts, ends)],
        "model": model,
    }


def analyze_csv(data: bytes, detector: Detector, model: str = "") -> dict:
    try:
        recording = pd.read_csv(io.BytesIO(data), usecols=["time_s", *GYRO])
    except (ValueError, pd.errors.ParserError) as error:
        raise ValueError(f"not a Watch recording CSV: {error}") from error
    return analyze(recording, detector, model)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("recording")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args(argv)
    detector, model = load_detector(args.model)
    with open(args.recording, "rb") as fh:
        print(json.dumps(analyze_csv(fh.read(), detector, model), indent=2))


if __name__ == "__main__":
    main()
