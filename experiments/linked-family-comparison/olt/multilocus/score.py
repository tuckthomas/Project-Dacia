"""Score frozen all-chromosome target panels against the original masked Olt fixture."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys

ARMS = ("rich_extended", "best_case")
PUBLISHED = "published_single"
SPLIT = "chromosome_single"
MULTI = "multilocus_matched"
PHYSICAL = "multilocus_physical_same_total"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect(fixture, destination, include_physical):
    sys.path.insert(0, str(fixture))
    import experiment as olt

    manifest, _, catalog, _ = olt.inputs(fixture)
    result = json.loads((fixture / "result.json").read_bytes())
    reads = [(destination, {"single": SPLIT, "multi": MULTI})]
    if include_physical:
        reads.append((destination / "physical", {"multi": PHYSICAL}))
    by_case = defaultdict(dict)
    for place, names in reads:
        receipt = json.loads((place / "receipts.json").read_bytes())
        if digest(place / "target_predictions.csv.gz") != receipt["predictions_sha256"]:
            raise ValueError("frozen run file mismatch")
        run_keys = {(r["arm"], r["chromosome"], r["method"]) for r in receipt["runs"]}
        needed = {(a, c, m) for a in ARMS for c in range(1, 23) for m in names}
        if run_keys != needed or len(receipt["runs"]) != len(needed):
            raise ValueError("unexpected run coverage")
        for arm in ARMS:
            baseline = next(
                r
                for r in result["provenance"]["runs"]
                if r["scenario"] == arm
                and r["setting"] == "default"
                and r["seed"] == 74001
            )
            if (
                baseline["pedigree_sha256"] != receipt["pedigree_sha256"]
                or baseline["observed_genotypes_sha256"]
                != receipt["cohorts"][arm]["all_marker_observed_sha256"]
                or result["provenance"]["manifest_sha256"] != receipt["manifest_sha256"]
            ):
                raise ValueError("inputs differ from published masked study")
        with gzip.open(place / "target_predictions.csv.gz", "rt") as f:
            for row in csv.DictReader(f):
                rs = row["rsid"]
                table = by_case[row["arm"], names[row["method"]]]
                if rs in table or int(row["chromosome"]) != catalog[rs].chromosome:
                    raise ValueError("duplicate or mismapped marker")
                table[rs] = [float(row[f"p{i}"]) for i in (0, 1, 2)]
    if (
        digest(fixture / "target_predictions.csv.gz")
        != result["provenance"]["predictions_sha256"]
    ):
        raise ValueError("published baseline changed")
    with gzip.open(fixture / "target_predictions.csv.gz", "rt") as f:
        baseline = list(csv.DictReader(f))
    for arm in ARMS:
        by_case[arm, PUBLISHED] = {
            r["rsid"]: [float(r[f"{arm}.default.p{i}"]) for i in (0, 1, 2)]
            for r in baseline
        }
    if any(tuple(d) != tuple(catalog) for d in by_case.values()):
        raise ValueError("incomplete posterior panel")
    # These target reports are opened after all inference panels have been frozen.
    truth = olt.comparison(fixture, manifest, catalog)
    if (
        hashlib.sha256(bytes(g != 9 for g in truth)).hexdigest()
        != result["provenance"]["comparison_mask_sha256"]
    ):
        raise ValueError("comparison mask mismatch")
    return olt, result, catalog, truth, by_case


def score(fixture, destination, include_physical):
    olt, result, catalog, truth, by_case = collect(
        fixture, destination, include_physical
    )
    comparisons = [(PUBLISHED, SPLIT), (PUBLISHED, MULTI), (SPLIT, MULTI)]
    if include_physical:
        comparisons.extend(
            [(MULTI, PHYSICAL), (PUBLISHED, PHYSICAL), (SPLIT, PHYSICAL)]
        )
    totals = defaultdict(Counter)
    per_chrom = defaultdict(Counter)
    paired = defaultdict(Counter)
    for arm in ARMS:
        methods = [PUBLISHED, SPLIT, MULTI] + ([PHYSICAL] if include_physical else [])
        for index, (rs, marker) in enumerate(catalog.items()):
            t = truth[index]
            if t == 9:
                continue
            states = {}
            for name in methods:
                pp = by_case[arm, name][rs]
                state, g = olt.probability_call(pp)
                states[name] = (state, g)
                for counter in (
                    totals[arm, name],
                    per_chrom[arm, name, marker.chromosome],
                ):
                    counter["n"] += 1
                    olt.tally(counter, state, g, t)
                    counter["argmax_correct"] += int(pp.index(max(pp)) == t)
                    counter["ties"] += int(pp.count(max(pp)) > 1)
            for base, test in comparisons:
                s0, g0 = states[base]
                s1, g1 = states[test]
                count = paired[arm, base, test]
                if s0 == "complete" and s1 == "complete":
                    count["both_complete"] += 1
                    count["both_complete_agree"] += int(g0 == g1)
                    count["both_complete_disagree"] += int(g0 != g1)
                elif s0 == "complete":
                    count["lost"] += 1
                    count["lost_correct"] += int(g0 == t)
                elif s1 == "complete":
                    count["gained"] += 1
                    count["gained_correct"] += int(g1 == t)
        published = next(
            s["alpha"]["default"] for s in result["scenarios"] if s["id"] == arm
        )
        for field in (
            "complete",
            "complete_correct",
            "one_copy",
            "one_copy_correct",
            "none",
            "ties",
        ):
            if totals[arm, PUBLISHED][field] != published[field]:
                raise ValueError("baseline does not reproduce")
        if published["maximum_correct"] != totals[arm, PUBLISHED]["argmax_correct"]:
            raise ValueError("baseline argmax does not reproduce")
    fields = [
        "n",
        "complete",
        "complete_correct",
        "one_copy",
        "one_copy_correct",
        "none",
        "argmax_correct",
        "ties",
    ]
    pair_fields = [
        "both_complete",
        "both_complete_agree",
        "both_complete_disagree",
        "gained",
        "gained_correct",
        "lost",
        "lost_correct",
    ]
    output = {
        "seed": 74001,
        "comparison_mask_sha256": result["provenance"]["comparison_mask_sha256"],
        "threshold": 0.90,
        "whole_panel": [
            {"arm": a, "method": m, **{f: cnt[f] for f in fields}}
            for (a, m), cnt in totals.items()
        ],
        "paired": [
            {
                "arm": a,
                "reference": ref,
                "comparison": comp,
                **{f: cnt[f] for f in pair_fields},
            }
            for (a, ref, comp), cnt in paired.items()
        ],
    }
    (destination / "summary.json").write_text(json.dumps(output, indent=2) + "\n")
    with (destination / "per_chromosome.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["arm", "method", "chromosome", *fields])
        for (a, method, c), counts in sorted(per_chrom.items()):
            w.writerow([a, method, c, *[counts[k] for k in fields]])
    print(json.dumps(output["whole_panel"], indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("fixture", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--primary-only", action="store_true")
    args = p.parse_args()
    score(args.fixture.resolve(), args.out.resolve(), not args.primary_only)
