import numpy as np
import pandas as pd
import pytest

from candidate_c import BAND, Detector, keep_runs


def windows(n=4000, seed=0):
    rng = np.random.default_rng(seed)
    tremor = rng.integers(0, 2, n)
    table = pd.DataFrame(rng.normal(size=(n, len(BAND))) + tremor[:, None], columns=BAND)
    table["tremor"] = tremor
    table["peak_hz"] = 5.0
    table["valid"] = True
    return table


def test_threshold_gives_the_requested_training_specificity():
    table = windows()
    detector = Detector.train(table, BAND, specificity=0.95)
    negatives = table[table["tremor"] == 0]
    assert 1 - detector.predict(negatives).mean() == pytest.approx(0.95, abs=0.01)


def test_peak_outside_the_band_or_invalid_window_is_never_tremor():
    table = windows()
    detector = Detector.train(table, BAND)
    tremor = table[table["tremor"] == 1].copy()
    assert detector.predict(tremor).any()
    assert not detector.predict(tremor.assign(peak_hz=9.0)).any()
    assert not detector.predict(tremor.assign(valid=False)).any()


def test_only_runs_of_min_run_windows_count_and_are_kept_whole():
    flags = np.array([1, 0, 1, 1, 0, 1, 1, 1, 1, 0], dtype=bool)
    assert keep_runs(flags, 3).tolist() == [False] * 5 + [True] * 4 + [False]
