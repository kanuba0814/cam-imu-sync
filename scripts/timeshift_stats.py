#!/usr/bin/env python3
"""Recompute the README's timeshift table from the Kalibr outputs in this repo.

Each camchain-imucam-*.yaml holds Kalibr's estimate of timeshift_cam_imu for
one recording. Runs are grouped by name prefix, as in
workspace/report/imu_cam_deterministic_sync_report.md:

  numbered 02-15  no sync node
  C*              sync v1
  D*              steady clock + driver changes
  E*              Phase 1A

Range and sample standard deviation are across recordings (and so across
boots); they measure how much the estimate moves, not absolute sync error.
Recordings whose output has no timeshift field (04, 06) are skipped.
"""
import pathlib
import re
import statistics
import sys

CONFIG = pathlib.Path(__file__).resolve().parents[1] / "workspace/kalibr/config"
GROUPS = [("no sync", r"\d+"), ("sync v1", r"C\d+"), ("steady + driver", r"D\d+"), ("Phase 1A", r"E\d+")]


def load(config=CONFIG):
    runs = {}
    for path in sorted(config.glob("camchain-imucam-*_mono.yaml")):
        name = re.search(r"kalibr_(\w+?)_mono\.yaml$", path.name).group(1)
        m = re.search(r"timeshift_cam_imu:\s*(-?[\d.eE+-]+)", path.read_text())
        if m:
            runs[name] = float(m.group(1)) * 1000.0  # ms
    return runs


def stats(runs):
    out = {}
    for label, pattern in GROUPS:
        values = [v for k, v in runs.items() if re.fullmatch(pattern, k)]
        out[label] = {
            "n": len(values),
            "mean_ms": statistics.fmean(values),
            "range_ms": max(values) - min(values),
            "stdev_ms": statistics.stdev(values),
        }
    return out


if __name__ == "__main__":
    for label, s in stats(load()).items():
        print(f"{label:16s} n={s['n']:2d}  mean={s['mean_ms']:9.2f} ms  "
              f"range={s['range_ms']:8.2f} ms  stdev={s['stdev_ms']:7.2f} ms")
    sys.exit(0)
