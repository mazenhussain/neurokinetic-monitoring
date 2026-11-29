"""Convert public motion datasets into the PoC CSV format.

Every recording becomes one CSV with these columns:

    time_s, gyro_x_deg_s, gyro_y_deg_s, gyro_z_deg_s  [, acc_x_g, acc_y_g, acc_z_g]

which matches the Watch app's export (PR #6) plus optional acceleration in g.
One index.csv lists every recording with its dataset, subject, group, task,
measured sample rate and largest gap, so the analysis code can read every
source the same way.

Commands (run `python convert_datasets.py <command> -h` for options):

    pads      PADS (PhysioNet), Apple Watch, both wrists, 100 Hz
    pdathome  Parkinson@Home (Radboud), wrist gyroscope with video tremor labels, 200 Hz -> 100 Hz
    pamap2    PAMAP2 (UCI), dominant-wrist IMU, 100 Hz
    wisdm     WISDM (UCI), smartwatch gyroscope, 20 Hz
    generic   any CSV with a header (watchHAR, CADDI, toothbrushing, SP22, ...)
    inspect   print the start of an unknown file so its columns can be identified
    check     summarise index.csv: recordings, hours, sample rates, gaps

Keep the downloaded data and the converted output OUTSIDE the git repo.
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import sys

import numpy as np
import pandas as pd

RAD_TO_DEG = 180.0 / math.pi
STANDARD_GRAVITY = 9.80665
GAP_LIMIT_S = 0.05  # PoC R6: a gap over 50 ms makes a window invalid
MIN_VALID_FS = 90.0  # PoC validity check on delivered sample rate

GYRO_COLS = ["gyro_x_deg_s", "gyro_y_deg_s", "gyro_z_deg_s"]
ACC_COLS = ["acc_x_g", "acc_y_g", "acc_z_g"]
INDEX_COLS = [
    "recording_id", "dataset", "subject", "group", "condition", "task", "wrist",
    "fs_hz", "n_samples", "duration_s", "max_gap_s", "has_acc", "source",
]

PADS_REST_TASKS = {"Relaxed", "RelaxedTask"}

PAMAP2_ACTIVITIES = {
    1: "lying", 2: "sitting", 3: "standing", 4: "walking", 5: "running",
    6: "cycling", 7: "nordic_walking", 9: "watching_tv", 10: "computer_work",
    11: "car_driving", 12: "ascending_stairs", 13: "descending_stairs",
    16: "vacuum_cleaning", 17: "ironing", 18: "folding_laundry",
    19: "house_cleaning", 20: "playing_soccer", 24: "rope_jumping",
}

WISDM_ACTIVITIES = {
    "A": "walking", "B": "jogging", "C": "stairs", "D": "sitting",
    "E": "standing", "F": "typing", "G": "brushing_teeth", "H": "eating_soup",
    "I": "eating_chips", "J": "eating_pasta", "K": "drinking",
    "L": "eating_sandwich", "M": "kicking", "O": "catching", "P": "dribbling",
    "Q": "writing", "R": "clapping", "S": "folding_clothes",
}

TIME_UNITS = {"s": 1.0, "ms": 1e-3, "us": 1e-6, "ns": 1e-9}


# --------------------------------------------------------------------------- helpers


def warn(msg: str) -> None:
    print(f"WARNING: {msg}", file=sys.stderr)


def to_seconds(t_raw: np.ndarray, unit: str = "auto") -> np.ndarray:
    """Convert a time column to seconds. 'auto' picks the unit that gives 1-2000 Hz."""
    t_raw = np.asarray(t_raw, dtype=float)
    if unit != "auto":
        return t_raw * TIME_UNITS[unit]
    steps = np.diff(t_raw)
    steps = steps[steps > 0]
    if steps.size == 0:
        raise ValueError("time column never increases; cannot detect its unit")
    median_step = float(np.median(steps))
    for name, factor in TIME_UNITS.items():
        dt = median_step * factor
        if 1 / 2000 <= dt <= 1.0:
            return t_raw * factor
    raise ValueError(f"cannot detect time unit (median step {median_step!r}); pass --time-unit")


def check_gyro_scale(gyro_deg: np.ndarray, label: str) -> None:
    """Warn when deg/s values look like they were never converted, or converted twice."""
    finite = gyro_deg[np.isfinite(gyro_deg).all(axis=1)]
    if finite.size == 0:
        return
    median_mag = float(np.median(np.linalg.norm(finite, axis=1)))
    if median_mag < 0.05:
        warn(f"{label}: median rotation {median_mag:.3f} deg/s is tiny; is the input really rad/s?")
    elif median_mag > 2000:
        warn(f"{label}: median rotation {median_mag:.0f} deg/s is huge; was it already deg/s?")


def write_recording(
    out_root: str,
    dataset: str,
    recording_id: str,
    t_s: np.ndarray,
    gyro_deg_s: np.ndarray,
    acc_g: np.ndarray | None = None,
    **meta,
) -> dict | None:
    """Write one recording and return its index row (None if it is empty)."""
    t_s = np.asarray(t_s, dtype=float)
    gyro_deg_s = np.asarray(gyro_deg_s, dtype=float)
    keep = np.isfinite(t_s) & np.isfinite(gyro_deg_s).all(axis=1)
    if acc_g is not None:
        acc_g = np.asarray(acc_g, dtype=float)
        keep &= np.isfinite(acc_g).all(axis=1)
    if keep.sum() < 2:
        return None
    order = np.argsort(t_s[keep], kind="stable")
    t_s = t_s[keep][order]
    gyro_deg_s = gyro_deg_s[keep][order]
    if acc_g is not None:
        acc_g = acc_g[keep][order]
    # Drop repeated timestamps (keeps the first sample of each).
    unique = np.concatenate([[True], np.diff(t_s) > 0])
    t_s, gyro_deg_s = t_s[unique], gyro_deg_s[unique]
    if acc_g is not None:
        acc_g = acc_g[unique]
    t_s = t_s - t_s[0]

    frame = pd.DataFrame(gyro_deg_s, columns=GYRO_COLS)
    frame.insert(0, "time_s", t_s)
    if acc_g is not None:
        frame[ACC_COLS] = acc_g
    check_gyro_scale(gyro_deg_s, recording_id)

    out_dir = os.path.join(out_root, dataset)
    os.makedirs(out_dir, exist_ok=True)
    frame.to_csv(os.path.join(out_dir, f"{recording_id}.csv"), index=False, float_format="%.6f")

    steps = np.diff(t_s)
    row = {
        "recording_id": recording_id,
        "dataset": dataset,
        "subject": "",
        "group": "",
        "condition": "",
        "task": "",
        "wrist": "",
        "fs_hz": round(1.0 / float(np.median(steps)), 3),
        "n_samples": len(t_s),
        "duration_s": round(float(t_s[-1]), 3),
        "max_gap_s": round(float(steps.max()), 4),
        "has_acc": acc_g is not None,
        "source": "",
    }
    row.update({k: v for k, v in meta.items() if k in row})
    return row


def save_index(out_root: str, dataset: str, rows: list[dict]) -> None:
    """Replace this dataset's rows in out_root/index.csv, keeping other datasets."""
    path = os.path.join(out_root, "index.csv")
    new = pd.DataFrame(rows, columns=INDEX_COLS)
    if os.path.exists(path):
        old = pd.read_csv(path, dtype=str, keep_default_na=False)
        old = old[old["dataset"] != dataset]
        new = pd.concat([old, new.astype(str)], ignore_index=True)
    os.makedirs(out_root, exist_ok=True)
    new.to_csv(path, index=False)
    print(f"{dataset}: wrote {len(rows)} recordings to {os.path.join(out_root, dataset)}")


def safe_id(*parts: object) -> str:
    return "_".join(re.sub(r"[^A-Za-z0-9.-]+", "-", str(p)).strip("-") for p in parts if str(p) != "")


def read_numeric_table(path: str, sep: str | None = None) -> pd.DataFrame:
    """Read a delimited numeric file with or without a header row."""
    kw = {"sep": sep, "engine": "python"} if sep is None else {"sep": sep}
    frame = pd.read_csv(path, header=None, **kw)
    first = pd.to_numeric(frame.iloc[0], errors="coerce")
    if first.isna().any():  # first row is a header
        frame = pd.read_csv(path, header=0, **kw)
    return frame


# --------------------------------------------------------------------------- PADS


def pads_conditions(root: str) -> dict[str, str]:
    """Map subject id (e.g. '001') to the condition string in patients/*.json."""
    conditions = {}
    for path in glob.glob(os.path.join(root, "patients", "*.json")):
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        sid = str(data.get("id") or data.get("subject_id") or re.findall(r"\d+", os.path.basename(path))[-1])
        cond = data.get("condition") or data.get("diagnosis") or ""
        conditions[sid.zfill(3)] = str(cond)
    if not conditions:
        warn("no patients/*.json found; groups will be blank")
    return conditions


def pads_group(condition: str) -> str:
    c = condition.strip().lower()
    if c.startswith("healthy"):
        return "HC"
    if c.startswith("parkinson"):  # "Atypical Parkinsonism" does not start with this
        return "PD"
    return "DD" if c else ""


def convert_pads(args: argparse.Namespace) -> None:
    conditions = pads_conditions(args.root)
    pattern = re.compile(r"(\d+)_(.+)_(LeftWrist|RightWrist)\.txt$")
    files = sorted(glob.glob(os.path.join(args.root, "movement", "timeseries", "*.txt")))
    if not files:
        sys.exit(f"no files in {os.path.join(args.root, 'movement', 'timeseries')}")
    if args.limit:
        files = files[: args.limit]
    rows = []
    for path in files:
        m = pattern.search(os.path.basename(path))
        if not m:
            warn(f"skipping unexpected file name {path}")
            continue
        sid, task, wrist = m.group(1).zfill(3), m.group(2), m.group(3)
        if args.rest_only and task not in PADS_REST_TASKS:
            continue
        values = read_numeric_table(path).to_numpy(dtype=float)
        if values.shape[1] == 7:  # time + accel xyz (g) + gyro xyz (rad/s)
            t_s = to_seconds(values[:, 0], args.time_unit)
            data = values[:, 1:]
        elif values.shape[1] == 6:
            t_s = np.arange(len(values)) / args.fs
            data = values
        else:
            warn(f"{path}: expected 6 or 7 columns, found {values.shape[1]}; skipped")
            continue
        condition = conditions.get(sid, "")
        row = write_recording(
            args.out, "pads", safe_id("pads", sid, task, wrist), t_s,
            data[:, 3:6] * RAD_TO_DEG, data[:, 0:3],
            subject=sid, group=pads_group(condition), condition=condition,
            task=task, wrist=wrist, source=os.path.relpath(path, args.root),
        )
        if row:
            rows.append(row)
    save_index(args.out, "pads", rows)


# --------------------------------------------------------------------------- Parkinson@Home


def pdathome_intervals(csv_path: str, t: np.ndarray, block_start: float, kind: str) -> pd.DataFrame:
    """Label rows (Start, Duration in samples) as intervals in sensor time.

    Start counts samples from the first sample after block_start, the label block's own start time.
    """
    table = pd.read_csv(csv_path)
    begin = np.searchsorted(t, block_start, side="right") + table["Start"].to_numpy() - 1
    end = begin + table["Duration"].to_numpy()
    last = len(t) - 1
    return pd.DataFrame({
        "kind": kind,
        "start_s": t[np.minimum(begin, last)],
        "end_s": t[np.minimum(end, last)],
        "code": table["Code"],
    })


def convert_pdathome(args: argparse.Namespace) -> None:
    """Needs labels_csv/ made by export_pdathome_labels.m (Python cannot read the label tables)."""
    import h5py
    from scipy.io import loadmat
    from scipy.signal import resample_poly

    labels_dir = os.path.join(args.root, "labels_csv")
    rows = []
    for group, label_file, conds in [("PD", "labels_PD_phys_tremor", ("premed", "postmed")),
                                     ("HC", "labels_HC_phys", ("pre", "post"))]:
        mat = loadmat(os.path.join(args.root, "video_annotations", label_file + ".mat"), squeeze_me=True)
        blocks = {str(b["id"]): b for b in mat["labels"]}
        sensor_file = os.path.join(args.root, "sensor_data", f"phys_cur_{group}_merged.mat")
        with h5py.File(sensor_file, "r") as f:
            phys = f["phys"]
            for i, ref in enumerate(phys["id"][:, 0]):
                sid = "".join(map(chr, f[ref][:].ravel()))
                side_file = os.path.join(labels_dir, f"{sid}_tremorside.txt")
                if os.path.exists(side_file):  # tremor was labelled on this side only
                    with open(side_file) as fh:
                        side = fh.read().strip()
                    wrists, condition = ["LW" if side == "left" else "RW"], "tremor PD"
                else:
                    wrists, condition = ["LW", "RW"], "non-tremor PD" if group == "PD" else "control"
                for wrist in wrists:
                    gyro = f[phys[wrist][i, 0]]["gyro"][:].T  # time_s, then x, y, z in deg/s
                    t = gyro[:, 0]
                    for cond in conds:
                        start = blocks[sid][f"{cond}start"]
                        if np.size(start) == 0:  # some controls have no "post" block
                            continue
                        keep = (t > start) & (t < blocks[sid][f"{cond}end"])
                        parts = [pdathome_intervals(os.path.join(labels_dir, f"{sid}_{cond}.csv"), t, start, "activity")]
                        if condition == "tremor PD":
                            parts.append(pdathome_intervals(
                                os.path.join(labels_dir, f"{sid}_{cond}_tremor.csv"), t,
                                blocks[sid][f"{cond}_tremorstart"], "tremor"))
                        rec_id = safe_id("pdathome", sid, wrist, cond)
                        row = write_recording(
                            args.out, "pdathome", rec_id, t[keep][::2], resample_poly(gyro[keep, 1:], 1, 2, axis=0, padtype="line"),
                            subject=sid, group=group, condition=condition, task=cond, wrist=wrist,
                            source=os.path.basename(sensor_file),
                        )
                        if row:
                            intervals = pd.concat(parts)
                            intervals[["start_s", "end_s"]] -= t[keep][0]
                            label_dir = os.path.join(args.out, "pdathome", "labels")
                            os.makedirs(label_dir, exist_ok=True)
                            intervals.to_csv(os.path.join(label_dir, rec_id + ".csv"), index=False)
                            rows.append(row)
    save_index(args.out, "pdathome", rows)


# --------------------------------------------------------------------------- PAMAP2


def convert_pamap2(args: argparse.Namespace) -> None:
    files = sorted(glob.glob(os.path.join(args.root, "**", "subject*.dat"), recursive=True))
    if not files:
        sys.exit(f"no subject*.dat files under {args.root}")
    rows = []
    for path in files:
        part = "optional" if "optional" in path.lower() else "protocol"
        sid = re.findall(r"\d+", os.path.basename(path))[-1]
        frame = pd.read_csv(path, sep=r"\s+", header=None).to_numpy(dtype=float)
        activity = frame[:, 1].astype(int)
        # Hand IMU (worn on the dominant wrist): cols 4-6 accel ±16 g (m/s²), 10-12 gyro (rad/s).
        run_starts = np.flatnonzero(np.diff(activity, prepend=activity[0] - 1))
        run_ends = np.append(run_starts[1:], len(activity))
        counts: dict[int, int] = {}
        for start, end in zip(run_starts, run_ends):
            act = activity[start]
            if act == 0:  # transient periods between activities
                continue
            block = frame[start:end]
            if block[-1, 0] - block[0, 0] < args.min_seconds:
                continue
            counts[act] = counts.get(act, 0) + 1
            name = PAMAP2_ACTIVITIES.get(act, f"activity{act}")
            row = write_recording(
                args.out, "pamap2", safe_id("pamap2", sid, part, name, counts[act]),
                block[:, 0], block[:, 10:13] * RAD_TO_DEG, block[:, 4:7] / STANDARD_GRAVITY,
                subject=sid, group="HC", task=name, wrist="DominantWrist",
                source=os.path.relpath(path, args.root),
            )
            if row:
                rows.append(row)
    save_index(args.out, "pamap2", rows)


# --------------------------------------------------------------------------- WISDM


def read_wisdm(path: str) -> pd.DataFrame:
    frame = pd.read_csv(path, header=None, names=["subject", "activity", "ts", "x", "y", "z"], dtype=str)
    frame["z"] = frame["z"].str.rstrip(";")
    for col in ["ts", "x", "y", "z"]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    return frame.dropna()


def convert_wisdm(args: argparse.Namespace) -> None:
    files = sorted(glob.glob(os.path.join(args.root, "**", "watch", "gyro", "*.txt"), recursive=True))
    if not files:
        sys.exit(f"no watch/gyro/*.txt files under {args.root}")
    rows = []
    for path in files:
        frame = read_wisdm(path)
        for (sid, code), block in frame.groupby(["subject", "activity"], sort=True):
            name = WISDM_ACTIVITIES.get(code.strip(), f"activity{code}")
            block = block.sort_values("ts")
            row = write_recording(
                args.out, "wisdm", safe_id("wisdm", sid, name),
                to_seconds(block["ts"].to_numpy(), args.time_unit),
                block[["x", "y", "z"]].to_numpy() * RAD_TO_DEG,
                subject=sid, group="HC", task=name, wrist="Wrist",
                source=os.path.relpath(path, args.root),
            )
            if row:
                rows.append(row)
    save_index(args.out, "wisdm", rows)


# --------------------------------------------------------------------------- generic


def pick_columns(frame: pd.DataFrame, spec: str) -> np.ndarray:
    """Select columns by name or 0-based position, e.g. 'gx,gy,gz' or '4,5,6'."""
    cols = []
    for item in spec.split(","):
        item = item.strip()
        cols.append(frame.columns[int(item)] if item.isdigit() and item not in frame.columns else item)
    missing = [c for c in cols if c not in frame.columns]
    if missing:
        raise KeyError(f"columns {missing} not found; available: {list(frame.columns)}")
    return frame[cols].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)


def convert_generic(args: argparse.Namespace) -> None:
    files = sorted(set(glob.glob(args.input, recursive=True)))
    if not files:
        sys.exit(f"no files match {args.input}")
    regex = re.compile(args.path_regex) if args.path_regex else None
    rows = []
    for path in files:
        meta = {"subject": args.subject, "task": args.task, "group": args.group, "wrist": args.wrist}
        if regex:
            m = regex.search(path.replace(os.sep, "/"))
            if not m:
                warn(f"{path}: --path-regex did not match; skipped")
                continue
            meta.update({k: v for k, v in m.groupdict().items() if v is not None})
        frame = pd.read_csv(path, sep=args.sep, engine="python" if args.sep is None else "c")
        gyro = pick_columns(frame, args.gyro_cols)
        if args.gyro_unit == "rad_s":
            gyro = gyro * RAD_TO_DEG
        if args.time_col:
            t_s = to_seconds(pick_columns(frame, args.time_col)[:, 0], args.time_unit)
        elif args.fs:
            t_s = np.arange(len(frame)) / args.fs
        else:
            sys.exit("give --time-col or --fs")
        acc = None
        if args.acc_cols:
            acc = pick_columns(frame, args.acc_cols)
            if args.acc_unit == "m_s2":
                acc = acc / STANDARD_GRAVITY
        rec_id = safe_id(args.dataset, meta["subject"], meta["task"], meta["wrist"],
                         os.path.splitext(os.path.basename(path))[0])
        row = write_recording(args.out, args.dataset, rec_id, t_s, gyro, acc,
                              source=path, **meta)
        if row:
            rows.append(row)
    save_index(args.out, args.dataset, rows)


# --------------------------------------------------------------------------- inspect / check


def inspect_file(args: argparse.Namespace) -> None:
    print(f"== {args.file}")
    with open(args.file, encoding="utf-8", errors="replace") as fh:
        for _ in range(args.lines):
            line = fh.readline()
            if not line:
                break
            print("   ", line.rstrip()[:200])
    frame = read_numeric_table(args.file, None)
    print(f"rows: {len(frame)}   columns: {len(frame.columns)}")
    print("columns:", list(frame.columns))
    numeric = frame.apply(pd.to_numeric, errors="coerce")
    for col in numeric.columns[:12]:
        series = numeric[col].dropna()
        if series.empty:
            continue
        step = np.median(np.diff(series.to_numpy())) if len(series) > 1 else float("nan")
        print(f"  {col!s:>28}: min {series.min():.4g}  max {series.max():.4g}  median step {step:.4g}")


def check_index(args: argparse.Namespace) -> None:
    path = os.path.join(args.out, "index.csv")
    if not os.path.exists(path):
        sys.exit(f"{path} not found; convert a dataset first")
    idx = pd.read_csv(path)
    print(f"{'dataset':<14}{'recordings':>11}{'subjects':>10}{'hours':>8}{'median Hz':>11}"
          f"{'<90 Hz':>8}{'gap>50ms':>10}  groups")
    for name, block in idx.groupby("dataset"):
        groups = ", ".join(f"{g}={n}" for g, n in block["group"].fillna("?").value_counts().items())
        print(f"{name:<14}{len(block):>11}{block['subject'].nunique():>10}"
              f"{block['duration_s'].sum() / 3600:>8.2f}{block['fs_hz'].median():>11.1f}"
              f"{(block['fs_hz'] < MIN_VALID_FS).sum():>8}{(block['max_gap_s'] > GAP_LIMIT_S).sum():>10}  {groups}")


# --------------------------------------------------------------------------- CLI


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def add_out(p):
        p.add_argument("--out", required=True, help="output folder (outside the repo)")

    p = sub.add_parser("pads", help="PADS from PhysioNet")
    p.add_argument("--root", required=True, help="unzipped PADS folder (contains movement/ and patients/)")
    add_out(p)
    p.add_argument("--rest-only", action="store_true", help="only the two resting tasks (Relaxed, RelaxedTask)")
    p.add_argument("--limit", type=int, default=0, help="convert only the first N files (for a quick check)")
    p.add_argument("--fs", type=float, default=100.0, help="sample rate if files have no time column")
    p.add_argument("--time-unit", default="auto", choices=["auto", *TIME_UNITS])
    p.set_defaults(func=convert_pads)

    p = sub.add_parser("pdathome", help="Parkinson@Home from Radboud (needs the label export, see docstring)")
    p.add_argument("--root", required=True, help="downloaded folder (contains sensor_data/ and labels_csv/)")
    add_out(p)
    p.set_defaults(func=convert_pdathome)

    p = sub.add_parser("pamap2", help="PAMAP2 from UCI")
    p.add_argument("--root", required=True, help="folder containing Protocol/ and Optional/")
    add_out(p)
    p.add_argument("--min-seconds", type=float, default=4.0, help="skip activity runs shorter than this")
    p.set_defaults(func=convert_pamap2)

    p = sub.add_parser("wisdm", help="WISDM smartwatch gyroscope from UCI")
    p.add_argument("--root", required=True, help="unzipped wisdm-dataset folder")
    add_out(p)
    p.add_argument("--time-unit", default="auto", choices=["auto", *TIME_UNITS])
    p.set_defaults(func=convert_wisdm)

    p = sub.add_parser("generic", help="any CSV with a header row")
    p.add_argument("--input", required=True, help="file or glob, quoted, e.g. 'watchHAR/**/smartwatch_*.csv'")
    p.add_argument("--dataset", required=True, help="short name, e.g. watchhar")
    add_out(p)
    p.add_argument("--gyro-cols", required=True, help="three column names or 0-based positions")
    p.add_argument("--gyro-unit", required=True, choices=["rad_s", "deg_s"])
    p.add_argument("--time-col", help="time column name or position")
    p.add_argument("--time-unit", default="auto", choices=["auto", *TIME_UNITS])
    p.add_argument("--fs", type=float, help="sample rate if there is no time column")
    p.add_argument("--acc-cols", help="three accelerometer columns (optional)")
    p.add_argument("--acc-unit", default="g", choices=["g", "m_s2"])
    p.add_argument("--path-regex", help="regex with named groups subject/task/wrist/group, matched on the path")
    p.add_argument("--subject", default="unknown")
    p.add_argument("--task", default="unknown")
    p.add_argument("--group", default="HC")
    p.add_argument("--wrist", default="")
    p.add_argument("--sep", default=None, help="delimiter; default guesses it")
    p.set_defaults(func=convert_generic)

    p = sub.add_parser("inspect", help="print the start of a file and its columns")
    p.add_argument("file")
    p.add_argument("--lines", type=int, default=6)
    p.set_defaults(func=inspect_file)

    p = sub.add_parser("check", help="summarise the converted data")
    add_out(p)
    p.set_defaults(func=check_index)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
