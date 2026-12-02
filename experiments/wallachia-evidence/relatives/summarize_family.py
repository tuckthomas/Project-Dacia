"""Pool fresh-seed counts and retain the range of paired gains across simulated families."""

import argparse
import csv
from pathlib import Path


def summarize(source, destination):
    with source.open() as f:
        rows = [r for r in csv.DictReader(f) if r["seed"] != "1476"]
    baseline = {r["seed"]: r for r in rows if r["arm"] == "baseline"}
    groups = {}
    for r in rows:
        groups.setdefault(r["arm"], []).append(r)
    with destination.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "arm",
                "scorable",
                "calls",
                "correct_calls",
                "direct_full",
                "direct_partial",
                "direct_neither",
                "coverage_pct",
                "agreement_pct",
                "correct_full_per_100",
                "paired_gain_min_pp",
                "paired_gain_max_pp",
            ]
        )
        for arm, arms in groups.items():
            assert len(arms) == len(baseline) == 12
            totals = [
                sum(int(r[k]) for r in arms)
                for k in (
                    "scorable",
                    "calls",
                    "correct_calls",
                    "direct_full",
                    "direct_partial",
                    "direct_neither",
                )
            ]
            scored, calls, correct, *_ = totals
            gains = [
                100
                * (int(r["correct_calls"]) - int(baseline[r["seed"]]["correct_calls"]))
                / int(r["scorable"])
                for r in arms
            ]
            writer.writerow(
                [
                    arm,
                    *totals,
                    *[
                        round(v, 3)
                        for v in (
                            100 * calls / scored,
                            100 * correct / calls,
                            100 * correct / scored,
                            min(gains),
                            max(gains),
                        )
                    ],
                ]
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("by_seed", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    summarize(args.by_seed, args.output)
