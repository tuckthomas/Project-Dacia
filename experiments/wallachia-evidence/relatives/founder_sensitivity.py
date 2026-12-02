"""Exploratory replay of the 13 baseline cohorts after disabling founder phase orientation."""

import argparse
import csv
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from family_study import SEEDS, TARGET, read_matrix


def run(work, output):
    from tinypeel.tinypeel import main as alphapeel
    from importlib.metadata import version

    assert version("AlphaPeel") == "1.4.0"
    pairs = {}
    for seed in SEEDS:
        folder = work / str(seed)
        prefix = folder / "no-founder"
        argv = [
            "-ped_file",
            str(work / "family.ped"),
            "-geno_file",
            str(folder / "baseline.geno"),
            "-method",
            "single",
            "-n_cycle",
            "5",
            "-out_digits",
            "6",
            "-no_dosage",
            "-geno_prob",
            "-no_phase_founder",
            "-out_file",
            str(prefix),
        ]
        with (
            (folder / "no-founder.log").open("w") as log,
            redirect_stderr(log),
            redirect_stdout(log),
        ):
            alphapeel(argv)
        raw = folder / "no-founder.geno_prob.txt"
        with raw.open() as f:
            text = "".join(row for row in f if row.split(maxsplit=1)[0] == TARGET)
        (folder / "no-founder.prob.tsv").write_text(text)
        raw.unlink()
        pairs[seed] = [folder / "baseline.prob.tsv", folder / "no-founder.prob.tsv"]
    with output.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "seed",
                "scorable",
                "default_calls",
                "default_correct",
                "switch_off_calls",
                "switch_off_correct",
                "default_only",
                "switch_off_only",
                "both_called_different",
            ]
        )
        for seed, paths in pairs.items():
            truth = read_matrix(work / str(seed) / "comparison.txt")[TARGET]
            called = []
            for path in paths:
                probs = [
                    list(map(float, r.split()[1:]))
                    for r in path.read_text().splitlines()
                ]
                assert len(probs) == 3 and all(len(p) == len(truth) for p in probs)
                called.append(
                    {
                        i: v.index(max(v))
                        for i, v in enumerate(zip(*probs))
                        if truth[i] != 9 and max(v) >= 0.90
                    }
                )
            a, b = called
            writer.writerow(
                [
                    seed,
                    sum(y != 9 for y in truth),
                    len(a),
                    sum(v == truth[i] for i, v in a.items()),
                    len(b),
                    sum(v == truth[i] for i, v in b.items()),
                    len(a.keys() - b.keys()),
                    len(b.keys() - a.keys()),
                    sum(a[i] != b[i] for i in a.keys() & b.keys()),
                ]
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.work, args.output)
