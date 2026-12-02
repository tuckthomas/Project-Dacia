"""Verify the original threshold set and deterministic evidence from the two sons."""

import argparse
from collections import Counter
import csv
from decimal import Decimal
import json
from pathlib import Path
import zipfile

from mendelian import Observation, infer_locus
from verify_relatives import (
    FIRST_CHILD, GP_TOLERANCE, SECOND_CHILD, TARGET, THRESHOLD, catalog_rows,
    genotype_table, original_target_calls, require,
)


def gp_by_site(text, marker_count):
    rows = [values for person, *values in (line.split() for line in text.splitlines()) if person == TARGET]
    require(len(rows) == 3 and all(len(row) == marker_count for row in rows), "Bad original target GP table.")
    for row in zip(*rows, strict=True):
        gp = tuple(Decimal(value) for value in row)
        require(all(p.is_finite() and 0 <= p <= 1 for p in gp) and abs(sum(gp) - 1) <= GP_TOLERANCE,
                "Bad original probability vector.")
        yield gp


def verify(fixture, archive_path, published, control_work=None):
    _, markers = catalog_rows(fixture / "markers.tsv")
    truth = original_target_calls(fixture, markers)
    with zipfile.ZipFile(archive_path) as archive:
        observed = genotype_table(archive.read("input/all.geno").decode("utf-8"))
        primary = archive.read("alpha-single.geno_prob.txt").decode("utf-8")
    with (published / "all_sites.csv").open(newline="", encoding="utf-8") as source:
        trace = list(csv.DictReader(source))
    with (published / "original_71.csv").open(newline="", encoding="utf-8") as source:
        reported_accepted = [row["rsid"] for row in csv.DictReader(source)]

    counts = Counter()
    accepted = []
    errors = []
    for i, (marker, record, dosage, gp) in enumerate(zip(markers, trace, truth, gp_by_site(primary, len(markers)), strict=True)):
        predicted = max(range(3), key=gp.__getitem__)
        called = gp[predicted] >= THRESHOLD
        inferred = infer_locus([Observation(observed[person][i]) for person in (FIRST_CHILD, SECOND_CHILD)])
        exact = {
            "panel_index_1based": str(i + 1), "rsid": marker["rsid"],
            "original_accepted": str(int(called)),
            "target_comparison_dosage": "" if dosage is None else str(dosage),
            "sons_forced_alleles": "+".join(("REF", "ALT")[copy] for copy in inferred.copies) or "neither",
            "sons_feasible_target_dosages": "|".join(map(str, inferred.candidates)),
        }
        require(all(record[key] == value for key, value in exact.items()), f"Original trace diverged at {marker['rsid']}.")
        require(tuple(Decimal(record[f"all_P{j}"]) for j in range(3)) == gp, "The trace changes a raw GP.")
        counts[f"catalog_{inferred.state}"] += 1
        if dosage is None:
            continue
        counts[f"comparable_{inferred.state}"] += 1
        if called:
            accepted.append(marker["rsid"])
            counts[f"accepted_{inferred.state}"] += 1
            if dosage != predicted:
                errors.append({
                    "marker": marker["rsid"], "truth_alt_dosage": dosage, "model_alt_dosage": predicted,
                    "model_probability": str(gp[predicted]), "logical_candidates": inferred.candidates,
                })
    require(accepted == reported_accepted, "Published threshold marker list differs.")

    controls = {}
    if control_work is not None:
        summary = json.loads((published / "summary.json").read_text())["scores"]
        rotated = genotype_table((control_work / "rotated.geno").read_text(encoding="utf-8"))
        require(rotated.keys() == observed.keys(), "Rotation changed the observer set.")
        shift, = [n for n in range(len(markers)) if all(
            rotated[person] == original[n:] + original[:n] for person, original in observed.items()
        )]
        for mode in ("sons_only", "sons_removed", "all_no_anchor", "sons_no_anchor", "rotated", "rotated_no_anchor"):
            data = (control_work / mode / "pred.geno_prob.txt").read_text(encoding="utf-8")
            probabilities = list(gp_by_site(data, len(markers)))
            if mode.startswith("rotated"):
                probabilities = probabilities[-shift:] + probabilities[:-shift]
            high = correct = 0
            for record, dosage, gp in zip(trace, truth, probabilities, strict=True):
                require(tuple(Decimal(record[f"{mode}_P{i}"]) for i in range(3)) == gp,
                        f"Control GP trace differs in {mode} at {record['rsid']}.")
                call = max(range(3), key=gp.__getitem__)
                if dosage is not None and gp[call] >= THRESHOLD:
                    high += 1
                    correct += dosage == call
            require((high, correct) == (summary[mode]["high"], summary[mode]["high_correct"]), "Control score differs.")
            controls[mode] = {"called": high, "correct": correct}

    return {"trace_rows_verified": len(trace), "states": dict(counts), "model_errors": errors, "controls": controls}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("published", type=Path)
    parser.add_argument("--control-work", type=Path)
    args = parser.parse_args()
    result = verify(args.fixture, args.archive, args.published, args.control_work)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
