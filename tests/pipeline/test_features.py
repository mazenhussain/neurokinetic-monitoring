import numpy as np
import pandas as pd
import pytest

import features as ft


def sine_window(freq, amplitude=20.0):
    t = np.arange(ft.WINDOW) / ft.FS
    return (amplitude * np.sin(2 * np.pi * freq * t))[None, :, None] * np.array([1.0, 0.5, 0.0])


@pytest.mark.parametrize("freq", [3.5, 4.3, 5.7, 7.5])
def test_peak_frequency_is_accurate(freq):
    assert ft.features(sine_window(freq))["peak_hz"][0] == pytest.approx(freq, abs=0.05)


def test_out_of_band_peak_is_reported_outside_the_band():
    assert ft.features(sine_window(9.0))["peak_hz"][0] == pytest.approx(9.0, abs=0.05)


def test_features_do_not_depend_on_watch_orientation():
    rng = np.random.default_rng(0)
    windows = rng.normal(size=(3, ft.WINDOW, 3)) + sine_window(5.0)
    rotation, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    np.testing.assert_allclose(ft.features(windows).to_numpy(), ft.features(windows @ rotation).to_numpy(), atol=1e-6)


def labelled(tremor_code_ranges, seconds=12):
    t = np.arange(seconds * ft.FS) / ft.FS
    rows = [("activity", 0, seconds, 1)] + [("tremor", a, b, c) for a, b, c in tremor_code_ranges]
    return t, np.zeros((len(t), 3)), pd.DataFrame(rows, columns=["kind", "start_s", "end_s", "code"])


def test_tremor_label_is_the_majority_and_not_assessable_windows_are_unlabelled():
    t, gyro, intervals = labelled([(0, 5, 1), (5, 12, 99)])
    # windows start at 0, 2, 4, 6, 8 s and hold 4, 3, 1, 0, 0 s of tremor; the rest is not assessable
    np.testing.assert_array_equal(ft.window_table(t, gyro, intervals)["tremor"], [1, 1, np.nan, np.nan, np.nan])


def test_recording_without_tremor_labels_is_all_negative():
    t, gyro, intervals = labelled([])
    assert (ft.window_table(t, gyro, intervals)["tremor"] == 0).all()


def test_activity_subcodes_are_merged():
    t, gyro, intervals = labelled([])
    intervals["code"] = 5.2
    assert (ft.window_table(t, gyro, intervals)["activity"] == 5).all()


def test_gap_makes_the_window_invalid():
    t, gyro, intervals = labelled([])
    t[600:] += 0.1  # a 0.1 s gap at 6 s, inside only the window that starts at 4 s
    assert ft.window_table(t, gyro, intervals)["valid"].tolist() == [True, True, False, True, True]


def test_live_one_window_at_a_time_matches_batch():
    rng = np.random.default_rng(1)
    windows = rng.normal(size=(4, ft.WINDOW, 3)) + sine_window(5.0)
    one_by_one = pd.concat([ft.features(windows[i:i + 1]) for i in range(4)], ignore_index=True)
    pd.testing.assert_frame_equal(ft.features(windows), one_by_one)
