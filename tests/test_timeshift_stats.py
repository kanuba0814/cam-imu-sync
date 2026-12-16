"""The README's timeshift table must follow from the Kalibr outputs in the repo."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from timeshift_stats import load, stats  # noqa: E402

S = stats(load())


def test_bag_counts_match_readme():
    assert [S[g]["n"] for g in ("no sync", "sync v1", "steady + driver", "Phase 1A")] == [11, 4, 18, 10]


def test_ranges_match_readme():
    assert round(S["no sync"]["range_ms"]) == 972
    assert round(S["sync v1"]["range_ms"]) == 191
    assert round(S["steady + driver"]["range_ms"], 1) == 924.6
    assert round(S["Phase 1A"]["range_ms"], 2) == 2.48


def test_phase1a_spread_and_offset():
    assert round(S["steady + driver"]["stdev_ms"]) == 251
    assert round(S["Phase 1A"]["stdev_ms"], 2) == 0.74
    # a constant offset remains; 2.48 ms is spread, not absolute error
    assert -16.0 < S["Phase 1A"]["mean_ms"] < -15.5
