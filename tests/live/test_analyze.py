import json
import threading
import urllib.request

import joblib
import numpy as np
import pandas as pd
import pytest

import features as ft
from analyze import GYRO, analyze, analyze_csv, load_detector, to_grid
from candidate_c import BAND, Detector
from server import make_server

RNG = np.random.default_rng(0)


def watch_times(seconds, start=0.0):
    """About 100 Hz with the Watch's timestamp jitter."""
    return start + np.cumsum(RNG.uniform(0.008, 0.012, int(seconds * ft.FS)))


def motion(t, tremor):
    noise = RNG.normal(scale=5, size=(len(t), 3))
    return noise + np.where(tremor[:, None], 30 * np.sin(2 * np.pi * 5 * t)[:, None] * [1, 0.5, 0.2], 0)


@pytest.fixture(scope="module")
def model(tmp_path_factory):
    t = np.arange(ft.WINDOW) / ft.FS
    tremor = np.repeat([0, 1], 300)
    windows = np.stack([motion(t, np.full(len(t), bool(k))) for k in tremor])
    table = ft.features(windows).assign(tremor=tremor, valid=True)
    path = tmp_path_factory.mktemp("model") / "synthetic.joblib"
    joblib.dump(Detector.train(table, BAND), path)
    return path


def recording(tremor_from=20, tremor_to=40, seconds=60):
    t = watch_times(seconds)
    return pd.DataFrame(np.column_stack([t, motion(t, (t >= tremor_from) & (t < tremor_to))]), columns=["time_s", *GYRO])


def test_to_grid_is_100_hz_and_keeps_real_gaps():
    t = np.concatenate([watch_times(10), watch_times(10, start=10.2)])
    grid, gyro = to_grid(t, np.column_stack([t, t, t]))
    steps = np.diff(grid)
    assert np.allclose(steps[steps < 0.05], 1 / ft.FS)
    assert (steps > ft.MAX_GAP_S).sum() == 1
    np.testing.assert_allclose(gyro[:, 0], grid)  # linear signal survives interpolation
    table = ft.signal_table(grid, gyro)
    assert not table["valid"].all() and table["valid"].any()


def test_tremor_section_is_found_and_quiet_recording_is_clean(model):
    detector, digest = load_detector(model)
    result = analyze(recording(), detector, digest)
    assert len(result["episodes"]) == 1
    start, end = result["episodes"][0]
    assert 16 <= start and end <= 44
    assert 10 <= result["tremor_s"] <= 22
    assert result["rate_hz"] == pytest.approx(100, abs=5)
    assert result["model"] == digest
    assert analyze(recording(tremor_from=0, tremor_to=0), detector)["episodes"] == []


def test_short_or_malformed_csv_is_rejected(model):
    detector, _ = load_detector(model)
    with pytest.raises(ValueError):
        analyze(recording(seconds=3), detector)
    with pytest.raises(ValueError):
        analyze_csv(b"a,b\n1,2\n", detector)


def test_server_saves_and_analyses_a_complete_recording(model, tmp_path):
    server = make_server("127.0.0.1", 0, str(model), str(tmp_path))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        body = recording().to_csv(index=False).encode()
        request = urllib.request.Request(f"{base}/complete/abc-123", data=body, method="POST",
                                         headers={"X-Watch-ID": "def-456"})
        with urllib.request.urlopen(request) as response:
            assert response.status == 200
            assert len(json.load(response)["episodes"]) == 1
        assert (tmp_path / "abc-123_def-456.csv").read_bytes() == body
        batch = urllib.request.Request(f"{base}/batch/abc-123", data=b"{}", method="POST")
        assert urllib.request.urlopen(batch).status == 204
    finally:
        server.shutdown()
