"""Tests for convert_datasets.py using small fake files in each dataset's layout."""

import json
import math

import numpy as np
import pandas as pd
import pytest

import convert_datasets as cd

FS = 100.0


def sine(n, freq, amp, fs=FS):
    t = np.arange(n) / fs
    return t, amp * np.sin(2 * math.pi * freq * t)


@pytest.fixture
def pads_root(tmp_path):
    root = tmp_path / "pads"
    (root / "patients").mkdir(parents=True)
    (root / "movement" / "timeseries").mkdir(parents=True)
    for sid, cond in [("001", "Parkinson's"), ("002", "Healthy"), ("003", "Atypical Parkinsonism")]:
        (root / "patients" / f"patient_{sid}.json").write_text(json.dumps({"id": sid, "condition": cond}))
        for task in ["Relaxed1", "DrinkGlas"]:
            for wrist in ["LeftWrist", "RightWrist"]:
                t, g = sine(1024, 5.0, 0.5)  # 0.5 rad/s = 28.6 deg/s
                cols = np.column_stack([t, np.zeros_like(t), np.zeros_like(t), np.ones_like(t), g, g, g])
                np.savetxt(root / "movement" / "timeseries" / f"{sid}_{task}_{wrist}.txt", cols, delimiter=",")
    return root


def test_pads_units_groups_and_rest_filter(pads_root, tmp_path):
    out = tmp_path / "out"
    cd.main(["pads", "--root", str(pads_root), "--out", str(out), "--rest-only"])
    idx = pd.read_csv(out / "index.csv")
    assert len(idx) == 6  # 3 subjects x 1 rest task x 2 wrists
    assert set(idx["task"]) == {"Relaxed1"}
    groups = dict(zip(idx["subject"].astype(str).str.zfill(3), idx["group"]))
    assert groups == {"001": "PD", "002": "HC", "003": "DD"}
    assert idx["fs_hz"].round().eq(100).all()
    rec = pd.read_csv(out / "pads" / "pads_001_Relaxed1_LeftWrist.csv")
    assert list(rec.columns) == ["time_s", *cd.GYRO_COLS, *cd.ACC_COLS]
    assert rec["gyro_x_deg_s"].abs().max() == pytest.approx(0.5 * cd.RAD_TO_DEG, rel=1e-3)
    assert rec["acc_z_g"].iloc[0] == pytest.approx(1.0)


def test_pads_all_tasks(pads_root, tmp_path):
    out = tmp_path / "out"
    cd.main(["pads", "--root", str(pads_root), "--out", str(out)])
    assert len(pd.read_csv(out / "index.csv")) == 12


@pytest.fixture
def pamap2_root(tmp_path):
    root = tmp_path / "PAMAP2" / "Protocol"
    root.mkdir(parents=True)
    n = 1100
    acts = np.r_[np.zeros(100), np.full(500, 4), np.zeros(50), np.full(450, 10)]
    data = np.full((n, 54), 0.0)
    data[:, 0] = np.arange(n) / FS
    data[:, 1] = acts
    data[:, 4:7] = [0.0, 0.0, cd.STANDARD_GRAVITY]
    _, g = sine(n, 2.0, 1.0)
    data[:, 10:13] = np.column_stack([g, g, g])
    data[200, 10] = np.nan  # a dropped wireless packet
    np.savetxt(root / "subject101.dat", data, fmt="%.6f")
    return root.parent


def test_pamap2_runs_units_and_gaps(pamap2_root, tmp_path):
    out = tmp_path / "out"
    cd.main(["pamap2", "--root", str(pamap2_root), "--out", str(out)])
    idx = pd.read_csv(out / "index.csv").set_index("task")
    assert set(idx.index) == {"walking", "computer_work"}
    assert idx.loc["walking", "max_gap_s"] == pytest.approx(0.02, abs=1e-6)  # NaN row became a gap
    rec = pd.read_csv(out / "pamap2" / f"{idx.loc['walking', 'recording_id']}.csv")
    assert rec["acc_z_g"].iloc[0] == pytest.approx(1.0)
    assert rec["gyro_x_deg_s"].abs().max() == pytest.approx(cd.RAD_TO_DEG, rel=1e-2)


def test_wisdm_semicolons_and_nanoseconds(tmp_path):
    folder = tmp_path / "wisdm-dataset" / "raw" / "watch" / "gyro"
    folder.mkdir(parents=True)
    lines = []
    for code in ["F", "G"]:
        for i in range(400):
            ts = 252207666810782 + i * 50_000_000  # 20 Hz in ns
            lines.append(f"1600,{code},{ts},0.1,-0.2,0.3;")
    (folder / "data_1600_gyro_watch.txt").write_text("\n".join(lines) + "\n")
    out = tmp_path / "out"
    cd.main(["wisdm", "--root", str(tmp_path / "wisdm-dataset"), "--out", str(out)])
    idx = pd.read_csv(out / "index.csv")
    assert set(idx["task"]) == {"typing", "brushing_teeth"}
    assert idx["fs_hz"].round().eq(20).all()
    rec = pd.read_csv(out / "wisdm" / "wisdm_1600_typing.csv")
    assert rec["gyro_z_deg_s"].iloc[0] == pytest.approx(0.3 * cd.RAD_TO_DEG, rel=1e-4)


def test_generic_path_regex_ms_time_and_deg(tmp_path):
    for user, task in [("user_01", "brushing_teeth"), ("user_02", "typing")]:
        folder = tmp_path / "watchHAR" / user / task
        folder.mkdir(parents=True)
        t, g = sine(500, 4.0, 30.0)
        pd.DataFrame({"timestamp_ms": t * 1000, "gx": g, "gy": g, "gz": g}).to_csv(
            folder / "smartwatch_right_hand.csv", index=False)
    out = tmp_path / "out"
    cd.main([
        "generic", "--input", str(tmp_path / "watchHAR" / "**" / "smartwatch_*.csv"),
        "--dataset", "watchhar", "--out", str(out),
        "--gyro-cols", "gx,gy,gz", "--gyro-unit", "deg_s", "--time-col", "timestamp_ms",
        "--path-regex", r"(?P<subject>user_\d+)/(?P<task>[^/]+)/",
    ])
    idx = pd.read_csv(out / "index.csv")
    assert set(zip(idx["subject"], idx["task"])) == {("user_01", "brushing_teeth"), ("user_02", "typing")}
    assert idx["fs_hz"].round().eq(100).all()


def test_index_keeps_other_datasets(pads_root, tmp_path):
    out = tmp_path / "out"
    cd.main(["pads", "--root", str(pads_root), "--out", str(out), "--rest-only"])
    cd.main(["pads", "--root", str(pads_root), "--out", str(out), "--rest-only"])  # re-run replaces, not duplicates
    assert len(pd.read_csv(out / "index.csv")) == 6


def test_time_unit_detection():
    assert cd.to_seconds(np.array([0, 10, 20]), "auto")[1] == pytest.approx(0.01)        # ms
    assert cd.to_seconds(np.array([0, 0.01, 0.02]), "auto")[1] == pytest.approx(0.01)    # s
    assert cd.to_seconds(np.array([0, 1e7, 2e7]), "auto")[1] == pytest.approx(0.01)      # ns


def test_check_runs(pads_root, tmp_path, capsys):
    out = tmp_path / "out"
    cd.main(["pads", "--root", str(pads_root), "--out", str(out)])
    cd.main(["check", "--out", str(out)])
    printed = capsys.readouterr().out
    assert "pads" in printed and "PD=4" in printed
