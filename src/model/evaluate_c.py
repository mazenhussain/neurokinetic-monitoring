"""Evaluate Candidate C on Parkinson@Home.

One tremor patient is locked away before any model is trained: the lower median of the
tremor patients when sorted by their number of tremor windows. The other 48 people are
the development set.

    python evaluate_c.py loso   --converted <dir> --features band|both
    python evaluate_c.py freeze --converted <dir> --features band|both --model <file>
    python evaluate_c.py test   --converted <dir> --model <file>

loso scores each development subject with a model trained on all the others. freeze trains
on all 48 and saves the model. test scores the locked patient, once.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pipeline"))
import features as ft  # noqa: E402
from candidate_c import BAND, CEPSTRAL, Detector  # noqa: E402

BENCHMARK = "Timmermans et al. 2025, leave-one-subject-out: sensitivity 0.61 (0.20), specificity 0.97 (0.05)"
ACTIVITIES = {1: "sitting", 2: "standing", 3: "walking", 4: "turning", 5: "stairs", 6: "laying", 7: "transitions",
              8: "crosstrainer", 9: "cycling", 10: "running", 11: "scooter", 12: "car", 13: "push-ups",
              99: "unknown", 0: "unlabelled"}


def load_windows(converted: str) -> pd.DataFrame:
    index = pd.read_csv(os.path.join(converted, "index.csv"), dtype=str)
    tables = []
    for rec in index[index["dataset"] == "pdathome"].itertuples():
        signal = pd.read_csv(os.path.join(converted, "pdathome", rec.recording_id + ".csv"))
        intervals = pd.read_csv(os.path.join(converted, "pdathome", "labels", rec.recording_id + ".csv"))
        table = ft.window_table(signal["time_s"].to_numpy(), signal.filter(like="gyro_").to_numpy(), intervals)
        tables.append(table.assign(recording=rec.recording_id, subject=rec.subject, condition=rec.condition, task=rec.task))
    return pd.concat(tables, ignore_index=True)


def locked_subject(windows: pd.DataFrame) -> str:
    counts = windows[windows["tremor"] == 1].groupby("subject").size().sort_values(kind="stable")
    return counts.index[(len(counts) - 1) // 2]


def labelled(windows: pd.DataFrame) -> pd.DataFrame:
    return windows[windows["valid"] & windows["tremor"].notna()]


def wilson(hits: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return np.nan, np.nan
    p, d = hits / n, 1 + z * z / n
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p + z * z / (2 * n)) / d - half, (p + z * z / (2 * n)) / d + half


def rates(windows: pd.DataFrame, predicted: pd.Series) -> pd.Series:
    tremor, other = windows["tremor"] == 1, windows["tremor"] == 0
    return pd.Series({
        "tremor_windows": tremor.sum(), "sensitivity": predicted[tremor].mean(),
        "other_windows": other.sum(), "specificity": 1 - predicted[other].mean(),
    })


def report(windows: pd.DataFrame, predicted: pd.Series) -> None:
    total = rates(windows, predicted)
    for name, hits, n, value in [("sensitivity", predicted[windows["tremor"] == 1].sum(), total["tremor_windows"], total["sensitivity"]),
                                 ("specificity", (~predicted[windows["tremor"] == 0]).sum(), total["other_windows"], total["specificity"])]:
        low, high = wilson(int(hits), int(n))
        print(f"pooled {name}: {value:.3f} (95% CI {low:.3f}-{high:.3f}, {int(hits)}/{int(n)} windows)")
    per_subject = pd.DataFrame({s: rates(g, predicted[g.index]) for s, g in windows.groupby("subject")}).T
    sens, spec = per_subject["sensitivity"].dropna(), per_subject["specificity"].dropna()
    print(f"per subject: sensitivity {sens.mean():.2f} ({sens.std():.2f}) over {len(sens)} tremor patients, "
          f"specificity {spec.mean():.2f} ({spec.std():.2f}) over {len(spec)} people")
    print(BENCHMARK)
    minutes = ft.STEP / ft.FS / 60  # per window
    patients = windows["condition"] == "tremor PD"
    false_per_hour = predicted[~patients].sum() * minutes / ((~patients).sum() * minutes / 60)
    print(f"tremor patients: {(windows['tremor'][patients] == 1).sum() * minutes:.0f} min of tremor on video, "
          f"{predicted[patients].sum() * minutes:.0f} min detected; "
          f"people without tremor: {false_per_hour:.2f} false tremor minutes per hour")
    by_activity = pd.DataFrame({ACTIVITIES.get(a, a): rates(g, predicted[g.index]) for a, g in windows.groupby("activity")}).T
    print("\nby activity:\n" + by_activity.round(2).to_string())
    by_medication = pd.DataFrame({t: rates(g, predicted[g.index]) for t, g in windows[patients].groupby("task")}).T
    print("\ntremor patients, before and after medication:\n" + by_medication.round(2).to_string())


def detect(detector: Detector, windows: pd.DataFrame) -> pd.Series:
    """Run the detector over each recording's full window sequence (runs need every window)."""
    return pd.concat([pd.Series(detector.detect(g), index=g.index) for _, g in windows.groupby("recording")])


def loso(windows: pd.DataFrame, columns: list[str]) -> None:
    predicted = pd.Series(False, index=windows.index)
    for subject in windows["subject"].unique():
        held_out = windows["subject"] == subject
        predicted[held_out] = detect(Detector.train(labelled(windows[~held_out]), columns), windows[held_out])
    scored = labelled(windows)
    report(scored, predicted[scored.index])


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["loso", "freeze", "test"])
    parser.add_argument("--converted", required=True, help="folder holding index.csv and pdathome/")
    parser.add_argument("--features", choices=["band", "both"], help="band: spectral band features; both: plus cepstral")
    parser.add_argument("--model", help="file to save (freeze) or load (test)")
    args = parser.parse_args(argv)

    windows = load_windows(args.converted)
    locked = locked_subject(windows)
    development = windows[windows["subject"] != locked]
    print(f"locked subject: {locked}; development subjects: {development['subject'].nunique()}\n")

    if args.command == "test":
        if os.path.exists(args.model + ".tested"):
            sys.exit(f"{args.model} has already been tested on the locked subject")
        held_out = windows[windows["subject"] == locked]
        predicted = detect(joblib.load(args.model), held_out)
        open(args.model + ".tested", "w").close()
        scored = labelled(held_out)
        report(scored, predicted[scored.index])
        return

    columns = BAND + CEPSTRAL if args.features == "both" else BAND
    if args.command == "loso":
        loso(development, columns)
    else:
        if os.path.exists(args.model):
            sys.exit(f"{args.model} already exists; the locked subject is tested once per frozen model")
        joblib.dump(Detector.train(labelled(development), columns), args.model)
        with open(args.model, "rb") as fh:
            print(f"froze {args.model}, sha256 {hashlib.sha256(fh.read()).hexdigest()[:12]}")


if __name__ == "__main__":
    main()
