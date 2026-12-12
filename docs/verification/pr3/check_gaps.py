from pathlib import Path
import csv
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from live.analyze import ft, to_grid


def write_gap_checks(output):
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["interval_ms", "sample_offset", "float_ms", "expected_invalid",
                     "observed_invalid", "matches_rule"])

    for interval_ms in (30, 49, 50, 51, 60, 100, 500):
        for offset in (410, 421, 437, 450, 499, 521, 650, 712, 799, 812, 875, 950):
            ticks = np.arange(1400) * 10
            ticks[offset:] += interval_ms - 10
            time = ticks / 1000
            gyro = np.zeros((len(time), 3))
            gyro[:, 0] = 10 * np.sin(2 * np.pi * 5 * time)

            grid, samples = to_grid(time, gyro)
            windows = ft.signal_table(grid, samples)
            observed = ft.window_starts(grid)[~windows.valid.to_numpy()]
            starts = range(0, len(time) - 400 + 1, 200)
            expected = [s for s in starts if interval_ms > 50 and s < offset < s + 400]
            measured_ms = round((time[offset] - time[offset - 1]) * 1000, 14)
            writer.writerow([interval_ms, offset, measured_ms, len(expected),
                             len(observed), np.array_equal(observed, expected)])


if __name__ == "__main__":
    write_gap_checks(sys.stdout)
