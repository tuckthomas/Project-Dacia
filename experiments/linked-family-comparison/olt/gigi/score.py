"""Compare three frozen UW posterior panels to the withheld Olt target."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys

from run import ARMS, checked, sha, write_json


def collect(folder, source_design=None):
    seal = json.loads((folder / "freeze.json").read_bytes())
    design_file = source_design or folder / "design.json"
    design = json.loads(
        checked(
            design_file,
            seal["source_design_sha256" if source_design else "design_sha256"],
        ).read_bytes()
    )
    pred = checked(folder / "target_predictions.csv.gz", seal["predictions_sha256"])
    by_arm = defaultdict(dict)
    with gzip.open(pred, "rt") as handle:
        for row in csv.DictReader(handle):
            table = by_arm[row["arm"]]
            if row["rsid"] in table:
                raise ValueError("Duplicate marker")
            table[row["rsid"]] = (
                int(row["consistent_iv"]),
                list(map(float, (row["p0"], row["p1"], row["p2"]))),
                row["framework"] == "1",
                int(row["chromosome"]),
            )
    return seal, design, by_arm


def score(fixture, destination):
    # Verify all three target panels before importing any scoring data.
    runs = {
        100: collect(destination),
        1000: collect(destination / "chain2"),
        "alternate100": collect(
            destination / "alternate100", destination / "chain2/design.json"
        ),
    }
    sys.path.insert(0, str(fixture.resolve()))
    import experiment as olt

    manifest, _, catalog, _ = olt.inputs(fixture)
    known = json.loads((fixture / "result.json").read_bytes())
    for n, (_, design, by_arm) in runs.items():
        if design["saved_IVs"] != (1000 if n == "alternate100" else n) or design[
            "manifest_sha256"
        ] != sha(fixture / "manifest.json"):
            raise ValueError("Run provenance mismatch")
        for arm in ARMS:
            published = next(
                r
                for r in known["provenance"]["runs"]
                if r["scenario"] == arm
                and r["setting"] == "default"
                and r["seed"] == 74001
            )
            if (
                tuple(by_arm[arm]) != tuple(catalog)
                or design["cohorts"][arm]["all_marker_observed_sha256"]
                != published["observed_genotypes_sha256"]
                or design["family_ped_sha256"] != published["pedigree_sha256"]
                or any(
                    record[3] != catalog[rs].chromosome
                    for rs, record in by_arm[arm].items()
                )
            ):
                raise ValueError("Run marker coverage or cohort inputs mismatch")
    truth = olt.comparison(fixture, manifest, catalog)
    mask = hashlib.sha256(bytes(t != 9 for t in truth)).hexdigest()
    if (
        mask != known["provenance"]["comparison_mask_sha256"]
        or sum(t != 9 for t in truth) != 2458
    ):
        raise ValueError("Olt target comparison mask mismatch")
    overall = defaultdict(Counter)
    by_chr = defaultdict(Counter)
    consistency = defaultdict(Counter)
    comparisons = defaultdict(Counter)
    equal_depth = defaultdict(Counter)
    same_chain_depth = defaultdict(Counter)
    quality = defaultdict(Counter)
    for rs, t in zip(catalog, truth, strict=True):
        if t == 9:
            continue
        for arm in ARMS:
            calls = []
            for n, (_, _, model) in runs.items():
                s, gp, framework, chrom = model[arm][rs]
                state, g = ("none", None) if s == 0 else olt.probability_call(gp)
                counts = Counter(
                    n=1,
                    framework=int(framework),
                    no_consistent_iv=int(s == 0),
                    one_to_nine_consistent=int(0 < s < 10),
                    ten_plus_consistent=int(s >= 10),
                )
                olt.tally(counts, state, g, t)
                if s:
                    counts["argmax_n"] += 1
                    counts["argmax_correct"] += int(gp.index(max(gp)) == t)
                    counts["ties"] += int(gp.count(max(gp)) > 1)
                overall[n, arm].update(counts)
                by_chr[n, arm, chrom].update(counts)
                consistency[n, arm][s] += 1
                quality[n, arm, "0" if s == 0 else "1-9" if s < 10 else "10+"].update(
                    counts
                )
                calls.append((state, g))
            for tables, first, second in [
                (comparisons, 0, 1),
                (equal_depth, 0, 2),
                (same_chain_depth, 2, 1),
            ]:
                (sa, ga), (sb, gb) = calls[first], calls[second]
                c = tables[arm]
                c["n"] += 1
                if sa == sb == "complete":
                    c["both_complete"] += 1
                    c["both_complete_same"] += int(ga == gb)
                    c["both_complete_disagree"] += int(ga != gb)
                if sa == "complete" and sb != "complete":
                    c["first_only_complete"] += 1
                if sa != "complete" and sb == "complete":
                    c["second_only_complete"] += 1
    summary = {
        "comparison_mask_sha256": mask,
        "predictions_sha256": {
            str(n): v[0]["predictions_sha256"] for n, v in runs.items()
        },
        "counts": {},
        "support_histograms": {},
        "support_groups": {},
        "paired_100_vs_1000": comparisons,
        "paired_100_vs_alternate100": equal_depth,
        "paired_alternate100_vs_1000": same_chain_depth,
    }
    for n in runs:
        summary["counts"][str(n)] = {a: overall[n, a] for a in ARMS}
        summary["support_histograms"][str(n)] = {
            a: dict(sorted(consistency[n, a].items())) for a in ARMS
        }
        summary["support_groups"][str(n)] = {
            a: {g: quality[n, a, g] for g in ["0", "1-9", "10+"]} for a in ARMS
        }
    write_json(destination / "summary.json", summary)
    fields = [
        "n",
        "framework",
        "no_consistent_iv",
        "one_to_nine_consistent",
        "ten_plus_consistent",
        "complete",
        "complete_correct",
        "one_copy",
        "one_copy_correct",
        "none",
        "argmax_n",
        "argmax_correct",
        "ties",
    ]
    with (destination / "per_chromosome.csv").open("w") as handle:
        w = csv.writer(handle, lineterminator="\n")
        w.writerow(["panel", "retained_iv", "arm", "chromosome", *fields])
        for (n, arm, c), counts in by_chr.items():
            w.writerow(
                [
                    n,
                    100 if n == "alternate100" else n,
                    arm,
                    c,
                    *[counts[f] for f in fields],
                ]
            )
    print(json.dumps(summary["counts"], indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("fixture", type=Path)
    p.add_argument("destination", type=Path)
    args = p.parse_args()
    score(args.fixture, args.destination)
