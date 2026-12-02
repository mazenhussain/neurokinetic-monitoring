"""Windows, labels and features shared by training and live inference.

Everything works on 100 Hz gyroscope windows of shape (n, 400, 3), deg/s.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view
from scipy.fft import dct
from scipy.signal import detrend

FS = 100  # Hz, the PoC rate
WINDOW = 4 * FS  # samples
STEP = 2 * FS
MAX_GAP_S = 0.05  # PoC validity rule: a longer gap makes a window invalid
NFFT = 20 * FS  # zero-padding gives a 0.05 Hz frequency grid

FREQS = np.fft.rfftfreq(NFFT, 1 / FS)
HANN = np.hanning(WINDOW)[None, :, None]
IN_BAND = (FREQS >= 3.5) & (FREQS <= 7.5)  # tremor band (D6)
LOW_BAND = (FREQS >= 0.3) & (FREQS < 3)  # voluntary movement
SEARCH = (FREQS >= 1) & (FREQS <= 15)  # where the dominant peak is looked for

# 15 triangular filters, evenly spaced over 0-25 Hz, for the cepstral features.
EDGES = np.linspace(0, 25, 17)
LO, MID, HI = EDGES[:-2, None], EDGES[1:-1, None], EDGES[2:, None]
FILTERS = np.clip(np.minimum((FREQS - LO) / (MID - LO), (HI - FREQS) / (HI - MID)), 0, None)

TREMOR_CODES = [1, 2, 3, 97]  # Parkinson@Home video codes: tremor visible
NO_TREMOR_CODES = [0, 96, 98]  # 99 (not assessable) is neither


def features(windows: np.ndarray) -> pd.DataFrame:
    """One row of features per window. Spectra are summed over the three axes, so
    they do not depend on how the watch sits on the wrist."""
    x = detrend(windows, axis=1) * HANN
    power = (np.abs(np.fft.rfft(x, NFFT, axis=1)) ** 2).sum(axis=2)
    band = power[:, IN_BAND]
    band_peak = FREQS[IN_BAND][band.argmax(axis=1)]
    near_peak = np.abs(FREQS[IN_BAND] - band_peak[:, None]) <= 0.5
    cepstrum = dct(np.log(power @ FILTERS.T + 1e-12), norm="ortho", axis=1)[:, :12]
    out = pd.DataFrame({
        "peak_hz": FREQS[SEARCH][power[:, SEARCH].argmax(axis=1)],
        "band_log": np.log10(band.sum(axis=1) + 1e-12),
        "concentration": (band * near_peak).sum(axis=1) / (band.sum(axis=1) + 1e-12),
        "prominence": np.log10(band.max(axis=1) / (np.median(power[:, SEARCH], axis=1) + 1e-12) + 1e-12),
        "move_log": np.log10((power[:, LOW_BAND].sum(axis=1) + 1e-12) / (band.sum(axis=1) + 1e-12)),
    })
    out[[f"cep_{i}" for i in range(12)]] = cepstrum
    return out


def sample_codes(intervals: pd.DataFrame, kind: str, t: np.ndarray) -> np.ndarray:
    """Label code of every sample, NaN where unlabelled."""
    codes = np.full(len(t), np.nan)
    for row in intervals[intervals["kind"] == kind].itertuples():
        codes[np.searchsorted(t, row.start_s):np.searchsorted(t, row.end_s)] = row.code
    return codes


def window_count(flags: np.ndarray, starts: np.ndarray) -> np.ndarray:
    """How many samples of each window have the flag set."""
    cumulative = np.concatenate([[0], np.cumsum(flags)])
    return cumulative[starts + WINDOW] - cumulative[starts]


def window_starts(t: np.ndarray) -> np.ndarray:
    return np.arange(0, len(t) - WINDOW + 1, STEP)


def signal_table(t: np.ndarray, gyro: np.ndarray) -> pd.DataFrame:
    """One row per 4 s window (2 s step): start time, validity and features, no labels.

    t must be on the 100 Hz grid apart from real gaps; a gap over MAX_GAP_S makes the
    windows across it invalid.
    """
    starts = window_starts(t)
    windows = sliding_window_view(gyro, WINDOW, axis=0)[starts].transpose(0, 2, 1)
    gaps = sliding_window_view(np.diff(t), WINDOW - 1)[starts].max(axis=1)
    table = features(windows)
    table.insert(0, "t_s", t[starts])
    table.insert(1, "valid", gaps <= MAX_GAP_S)
    return table


def window_table(t: np.ndarray, gyro: np.ndarray, intervals: pd.DataFrame) -> pd.DataFrame:
    """One row per 4 s window (2 s step): start time, validity, labels and features.

    tremor is 1 or 0 by majority of the window's samples (NaN if "not assessable" wins).
    Recordings without tremor labels belong to people without tremor, so every window is 0.
    activity is the majority activity code, with sub-codes merged (5.1 -> 5).
    """
    starts = window_starts(t)
    activity = np.nan_to_num(np.floor(sample_codes(intervals, "activity", t))).astype(int)
    classes = np.unique(activity)
    counts = np.stack([window_count(activity == c, starts) for c in classes])

    if (intervals["kind"] == "tremor").any():
        code = sample_codes(intervals, "tremor", t)
        tremor_n = window_count(np.isin(code, TREMOR_CODES), starts)
        no_tremor_n = window_count(np.isin(code, NO_TREMOR_CODES), starts)
        not_assessable_n = WINDOW - tremor_n - no_tremor_n
        tremor = np.array([1.0, 0.0, np.nan])[np.stack([tremor_n, no_tremor_n, not_assessable_n]).argmax(axis=0)]
    else:
        tremor = np.zeros(len(starts))

    table = signal_table(t, gyro)
    table.insert(2, "tremor", tremor)
    table.insert(3, "activity", classes[counts.argmax(axis=0)])
    return table
