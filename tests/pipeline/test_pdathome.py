import h5py
import numpy as np
import pandas as pd
import pytest
from scipy.io import savemat

import convert_datasets as cd

FS = 200
SECONDS = 20
GYRO = {"LW": 1.0, "RW": 2.0}  # constant deg/s per wrist, so the written wrist can be told apart


def write_sensor_file(path, ids):
    """HDF5 laid out like Parkinson@Home: phys.id / LW / RW are columns of object references."""
    t = np.arange(SECONDS * FS) / FS
    with h5py.File(path, "w") as f:
        phys, refs = f.create_group("phys"), f.create_group("#refs#")
        for name in ["id", "LW", "RW"]:
            phys.create_dataset(name, (len(ids), 1), dtype=h5py.ref_dtype)
        for i, sid in enumerate(ids):
            chars = refs.create_dataset(f"id{i}", data=np.array([[ord(c)] for c in sid], dtype=np.uint16))
            phys["id"][i, 0] = chars.ref
            for wrist, value in GYRO.items():
                sensor = refs.create_group(f"{wrist}{i}")
                sensor["gyro"] = np.vstack([t, np.full((3, len(t)), value)])
                phys[wrist][i, 0] = sensor.ref


def write_labels(root, file, fields, rows):
    """One label struct array in a .mat file; rows is a list of tuples matching fields."""
    dtype = [(name, object) for name in fields]
    savemat(root / "video_annotations" / f"{file}.mat", {"labels": np.array(rows, dtype=dtype)})


def test_pdathome_crops_decimates_picks_the_tremor_side_and_aligns_labels(tmp_path):
    root, out = tmp_path / "pah", tmp_path / "out"
    for folder in ["sensor_data", "video_annotations", "labels_csv"]:
        (root / folder).mkdir(parents=True)
    write_sensor_file(root / "sensor_data" / "phys_cur_PD_merged.mat", ["pd02", "pd01"])
    write_sensor_file(root / "sensor_data" / "phys_cur_HC_merged.mat", ["hc01", "hc02"])
    fields = ["id", "premedstart", "premedend", "postmedstart", "postmedend", "premed_tremorstart", "postmed_tremorstart"]
    write_labels(root, "labels_PD_phys_tremor", fields,
                 [("pd02", 2.0, 12.0, 14.0, 18.0, 4.0, 15.0), ("pd01", 2.0, 12.0, 14.0, 18.0, 0.0, 0.0)])
    write_labels(root, "labels_HC_phys", ["id", "prestart", "preend", "poststart", "postend"],
                 [("hc01", 2.0, 12.0, 14.0, 18.0), ("hc02", 2.0, 12.0, np.array([]), np.array([]))])  # hc02 has no "post" block
    for sid, cond in [(s, c) for s in ["pd01", "pd02"] for c in ["premed", "postmed"]] + \
                     [(s, c) for s in ["hc01", "hc02"] for c in ["pre", "post"]]:
        pd.DataFrame({"Start": [1], "Duration": [400], "Code": [2]}).to_csv(root / "labels_csv" / f"{sid}_{cond}.csv", index=False)
    pd.DataFrame({"Start": [1], "Duration": [200], "Code": [1]}).to_csv(root / "labels_csv" / "pd02_premed_tremor.csv", index=False)
    pd.DataFrame({"Start": [1], "Duration": [200], "Code": [1]}).to_csv(root / "labels_csv" / "pd02_postmed_tremor.csv", index=False)
    (root / "labels_csv" / "pd02_tremorside.txt").write_text("left\n")

    cd.main(["pdathome", "--root", str(root), "--out", str(out)])

    index = pd.read_csv(out / "index.csv").set_index("recording_id")
    assert len(index) == 2 + 4 + 6  # pd02: left wrist only; everyone else: both wrists; hc02: "pre" only
    assert index.loc["pdathome_pd02_LW_premed", "condition"] == "tremor PD"
    assert "pdathome_pd02_RW_premed" not in index.index
    assert index.loc["pdathome_pd02_LW_premed", "fs_hz"] == 100
    signal = pd.read_csv(out / "pdathome" / "pdathome_pd02_LW_premed.csv")
    assert signal["gyro_x_deg_s"].between(0.99, 1.01).all()  # a decimating filter must not change a constant
    assert signal["time_s"].iloc[-1] == pytest.approx(9.99, abs=0.005)  # samples strictly between 2 and 12 s
    labels = pd.read_csv(out / "pdathome" / "labels" / "pdathome_pd02_LW_premed.csv").set_index("kind")
    # the tremor block starts at 4.0 s, the recording at 2.0 s, so the 1 s tremor label sits at 2.0-3.0 s
    assert labels.loc["tremor", ["start_s", "end_s"]].tolist() == pytest.approx([2.0, 3.0], abs=0.001)
