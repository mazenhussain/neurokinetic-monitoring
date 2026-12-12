from pathlib import Path
import argparse
import sys

import pandas as pd
import t3_generate


def evaluate(repo):
    sys.path.insert(0, str(repo.resolve() / "src"))
    from live.analyze import to_grid, ft

    rows = []
    for case in t3_generate.cases():
        if case["calibration_or_evaluation"] != "evaluation":
            continue
        time, rotation, _ = t3_generate.generate(case)
        grid, samples = to_grid(time, rotation)
        windows = ft.signal_table(grid, samples)
        if windows.empty or not windows.valid.all():
            raise ValueError(f"Missing or invalid windows in {case['case_id']}")
        peaks = windows.peak_hz
        rows.append({
            **case,
            "n": len(windows),
            "within": (peaks.sub(case["freq_hz"]).abs() <= 0.25).sum(),
            "gate": peaks.between(3.5, 7.5).sum(),
        })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", nargs="?", type=Path, default=Path(__file__).resolve().parents[3], help="Path to the neurokinetic-monitoring checkout")
    results = evaluate(parser.parse_args().repo)
    inside = results[results.in_band == 1]
    outside = results[results.in_band == 0]
    print(inside.groupby(["condition", "target_rms_dps"])[["within", "n"]].sum().to_string())
    print(f"In-band peaks within tolerance: {inside.within.sum()}/{inside.n.sum()}")
    print(f"Out-of-band peaks passing the frequency rule: {outside.gate.sum()}/{outside.n.sum()}")
