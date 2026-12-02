"""Independently check the primary and founder-phase density results and hashes."""

import argparse
from collections import Counter
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from verify_relatives import GP_TOLERANCE, TARGET, THRESHOLD, read_pedigree, require, target_ancestors


def table(path, delimiter=","):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source, delimiter=delimiter))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_index(runs):
    result = {(row["case"], row["arm"]): row for row in runs}
    require(len(result) == len(runs) == 24, "Expected 24 distinct seed/arm runs.")
    return result


def text_rows(path):
    return [line.split() for line in path.read_text(encoding="utf-8").splitlines()]


def read_matrix(path, count):
    rows = {}
    for person, *values in text_rows(path):
        require(person not in rows and len(values) == count and set(values) <= {"0", "1", "2", "9"}, "Bad density matrix.")
        rows[person] = values
    return rows


def score(truth, probabilities):
    require(probabilities.keys() == truth.keys(), "Prediction and comparison markers differ.")
    counts = dict.fromkeys(("complete", "complete_correct", "partial", "partial_correct", "unresolved"), 0)
    for marker, gp in probabilities.items():
        require(all(p.is_finite() and 0 <= p <= 1 for p in gp)
                and abs(sum(gp) - 1) <= GP_TOLERANCE, "Invalid probability.")
        best = max(range(3), key=gp.__getitem__)
        dosage = truth[marker]
        if gp[best] >= THRESHOLD:
            counts["complete"] += 1
            counts["complete_correct"] += dosage == best
        else:
            presence = (1 - gp[2], 1 - gp[0])
            allele = max(range(2), key=presence.__getitem__)
            if presence[allele] >= THRESHOLD:
                counts["partial"] += 1
                counts["partial_correct"] += dosage > 0 if allele else dosage < 2
            else:
                counts["unresolved"] += 1
    return counts


def verify(fixture, work, published, fit_directory):
    frozen_anchors = [
        (row["rsid"], row["position"]) for row in table(fixture / "markers.tsv", "\t")
        if row["chromosome"] == "22"
    ]
    manifest = json.loads((fixture / "manifest.json").read_text())
    observed_ids = set(manifest["observed_cohort"]["person_ids"])
    require(len(observed_ids) == 18 and len(frozen_anchors) == 112, "Unexpected fixture panel or cohort.")
    expected = {int(row["seed"]): row for row in table(published / "per_seed.csv")}
    require(set(expected) == set(range(22001, 22013)), "The density seed roster differs.")
    receipts = run_index(json.loads((published / "evidence.json").read_text())["runs"])
    inputs = run_index(json.loads((work / "inputs.json").read_text()))
    fits = run_index(json.loads((work / fit_directory / "inference.json").read_text())["runs"])
    pedigree_hash = digest(work / "inputs/r01/sparse/family.ped")
    pedigree = read_pedigree(work / "inputs/r01/sparse/family.ped")
    require(not (target_ancestors(pedigree) | {TARGET}) & observed_ids, "Masked target or ancestor in cohort.")
    totals = {arm: Counter() for arm in ("sparse", "dense")}
    anchor_cells = 0
    for seed, published_seed in sorted(expected.items()):
        case = f"r{seed - 22000:02}"
        truth_path = work / "scoring" / case / "truth.tsv"
        truth = {marker: int(call) for marker, call in text_rows(truth_path)}
        require(list(truth) == [marker for marker, _ in frozen_anchors] and set(truth.values()) <= {0, 1, 2},
                f"Changed comparison truth in {case}.")
        maps = {}
        matrices = {}
        for arm, size in (("sparse", 112), ("dense", 1120)):
            key = (case, arm)
            source = work / "inputs" / case / arm
            fit = work / fit_directory / case / arm
            raw_path = fit / "alpha.geno_prob.txt"
            gp_path = fit / "anchor_predictions.tsv"
            checks = {
                "pedigree_sha256": digest(source / "family.ped"),
                "map_sha256": digest(source / "chr22.map"),
                "genotypes_sha256": digest(source / "observed.geno"),
                "target_truth_sha256": digest(truth_path),
                "raw_output_sha256": digest(raw_path),
                "target_prediction_sha256": digest(gp_path),
            }
            expected_hashes = inputs[key] | fits[key]
            require(receipts[key]["seed"] == inputs[key]["seed"] == seed, "Receipt seed mismatch.")
            require(all(value == receipts[key][name] == expected_hashes[name] for name, value in checks.items()),
                    f"Hash mismatch for {case} {arm}.")
            require(checks["pedigree_sha256"] == pedigree_hash, "The fixed pedigree changed.")
            map_rows = text_rows(source / "chr22.map")
            maps[arm] = [(marker, position) for chrom, marker, position in map_rows]
            coordinates = [int(position) for _, position in maps[arm]]
            require(len(map_rows) == size and all(row[0] == "22" for row in map_rows)
                    and coordinates == sorted(set(coordinates))
                    and len({marker for marker, _ in maps[arm]}) == size, "Invalid density map.")
            offset = {marker: index for index, (marker, _) in enumerate(maps[arm])}
            matrices[arm] = read_matrix(source / "observed.geno", size)
            require(matrices[arm].keys() == observed_ids, "Density cohort changed.")
            from_engine = [values for person, *values in text_rows(raw_path) if person == TARGET]
            require(len(from_engine) == 3 and all(len(row) == size for row in from_engine), "Wrong target engine rows.")
            anchor_rows = table(gp_path, "\t")
            require([row["marker"] for row in anchor_rows] == list(truth), "Anchor order or list changed.")
            probabilities = {
                row["marker"]: tuple(Decimal(row[f"p{i}"]) for i in range(3)) for row in anchor_rows
            }
            for marker, gp in probabilities.items():
                require(gp == tuple(Decimal(row[offset[marker]]) for row in from_engine), "Wrong projected probability.")
            metrics = score(truth, probabilities)
            require(all(number == int(published_seed[f"{arm}_{name}"]) for name, number in metrics.items()),
                    f"Published scores differ for {case} {arm}.")
            totals[arm].update(metrics)
        require(maps["sparse"] == frozen_anchors, "The sparse panel changed.")
        require(maps["dense"][0] == frozen_anchors[0] and maps["dense"][-1] == frozen_anchors[-1],
                "Physical span changed between arms.")
        offsets = {value: index for index, value in enumerate(maps["dense"])}
        for person in observed_ids:
            require(matrices["sparse"][person] == [matrices["dense"][person][offsets[site]] for site in frozen_anchors],
                    "A shared observer anchor value or no-call changed.")
            anchor_cells += len(frozen_anchors)
    summary = json.loads((published / "summary.json").read_text())
    for arm, totals_by_arm in totals.items():
        require(all(count == summary["arms"][arm][name] for name, count in totals_by_arm.items()),
                "Published aggregate differs from independent counts.")
    return {"seed_start": 22001, "seed_end": 22012, "seed_arm_hash_checks": 144,
            "matched_observer_anchor_cells": anchor_cells, "agreeing_seed_arm_scores": 24,
            "metrics": {arm: dict(counts) for arm, counts in totals.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("published", type=Path)
    parser.add_argument("--replay-work", type=Path)
    args = parser.parse_args()
    results = {"primary": verify(args.fixture, args.work, args.published, "fits")}
    sensitivity = args.published / "sensitivity"
    if sensitivity.is_dir():
        results["founder_phase_sensitivity"] = verify(args.fixture, args.work, sensitivity, "sensitivity")
    if args.replay_work is not None:
        results["fresh_primary_replay"] = verify(args.fixture, args.replay_work, args.published, "fits")
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
