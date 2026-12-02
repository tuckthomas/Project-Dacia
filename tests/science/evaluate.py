"""Independent scalar reference for one masked target on a frozen synthetic panel."""

import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import sys


COPY_COUNTS = {
    "unresolved": 0,
    "conflict": 0,
    "parent_unassigned": 0,
    "partial": 1,
    "diploid": 2,
}


def expected_inherited_coverage(tested_children, grandchildren_per_untyped_child):
    """Plan §2.2. Each distinct untyped branch contributes one independent factor."""
    if type(tested_children) is not int or tested_children < 0:
        raise ValueError("Expected a nonnegative number of directly tested children.")
    absent = Fraction(1, 2 ** tested_children)
    for count in grandchildren_per_untyped_child:
        if type(count) is not int or count < 0:
            raise ValueError("Expected a nonnegative number of grandchildren per branch.")
        absent *= (1 + Fraction(1, 2 ** count)) / 2
    return 1 - absent


def panel_digest(panel):
    encoded = json.dumps(panel, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("ascii")).hexdigest()


def require_fields(value, fields):
    if not isinstance(value, dict) or value.keys() != set(fields):
        raise ValueError("Missing or unexpected fields.")


def valid_id(value):
    return isinstance(value, str) and bool(value.strip())


def is_allele(value):
    return type(value) is int and value in (0, 1)


def checked_rows(document, schema, digest, markers):
    require_fields(document, ("schema", "panel_sha256", "rows"))
    if document["schema"] != schema or document["panel_sha256"] != digest:
        raise ValueError("Schema or panel digest mismatch.")
    rows = document["rows"]
    if not isinstance(rows, dict) or rows.keys() != markers:
        raise ValueError("Every eligible marker needs exactly one explicit row.")
    return rows


def check_prediction(row):
    require_fields(row, ("state", "copies"))
    state, copies = row["state"], row["copies"]
    if not isinstance(state, str) or state not in COPY_COUNTS:
        raise ValueError("Unsupported prediction state.")
    if not isinstance(copies, list) or len(copies) != COPY_COUNTS[state]:
        raise ValueError("Prediction copy count disagrees with state.")
    for copy in copies:
        require_fields(copy, ("allele", "basis"))
        if not is_allele(copy["allele"]) or copy["basis"] not in ("supported", "imputed"):
            raise ValueError("Unsupported allele or evidence basis.")


def ratio(numerator, denominator):
    value = numerator / denominator if denominator else None
    return {"numerator": numerator, "denominator": denominator, "value": value}


def evaluate(panel, predictions, truth):
    require_fields(panel, ("schema", "case", "target", "catalog", "eligible_markers"))
    if panel["schema"] != "scalar-panel-v1" or not all(
        valid_id(panel[key]) for key in ("case", "target", "catalog")
    ):
        raise ValueError("Invalid panel header.")
    markers = panel["eligible_markers"]
    if not isinstance(markers, list) or not all(map(valid_id, markers)):
        raise ValueError("Invalid eligible marker list.")
    marker_set = set(markers)
    if len(marker_set) != len(markers):
        raise ValueError("Duplicate eligible marker.")
    digest = panel_digest(panel)
    calls = checked_rows(predictions, "scalar-predictions-v1", digest, marker_set)
    genotypes = checked_rows(truth, "scalar-truth-v1", digest, marker_set)

    states = Counter(dict.fromkeys(COPY_COUNTS, 0))
    supported = imputed = truth_loci = 0
    called_truth = exact = nonref_called = nonref_exact = 0
    partial_truth = partial_compatible = 0
    for marker in markers:
        row, genotype = calls[marker], genotypes[marker]
        check_prediction(row)
        state = row["state"]
        states[state] += 1
        for copy in row["copies"]:
            if copy["basis"] == "supported":
                supported += 1
            else:
                imputed += 1

        if genotype is None:
            continue
        if not isinstance(genotype, list) or len(genotype) != 2 or not all(map(is_allele, genotype)):
            raise ValueError("Truth must be null or two biallelic allele indices.")
        truth_loci += 1
        if state == "partial":
            partial_truth += 1
            partial_compatible += row["copies"][0]["allele"] in genotype
        elif state == "diploid":
            predicted_dosage = sum(copy["allele"] for copy in row["copies"])
            true_dosage = sum(genotype)
            match = predicted_dosage == true_dosage
            called_truth += 1
            exact += match
            if predicted_dosage or true_dosage:
                nonref_called += 1
                nonref_exact += match

    loci = len(markers)
    return {
        "schema": "scalar-summary-v1",
        "panel_sha256": digest,
        "eligible_loci": loci,
        "eligible_truth_loci": truth_loci,
        "state_counts": dict(states),
        "metrics": {
            "supported_copy_coverage": ratio(supported, 2 * loci),
            "imputed_copy_fraction": ratio(imputed, 2 * loci),
            "reported_copy_fraction": ratio(supported + imputed, 2 * loci),
            "diploid_completeness": ratio(states["diploid"], loci),
            "conditional_concordance": ratio(exact, called_truth),
            "genotype_error_rate": ratio(called_truth - exact, called_truth),
            "joint_correct_call_fraction": ratio(exact, truth_loci),
            "nonreference_concordance": ratio(nonref_exact, nonref_called),
            "partial_allele_compatibility": ratio(partial_compatible, partial_truth),
        },
    }


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key.")
        result[key] = value
    return result


def read_document(path):
    with open(path, encoding="utf-8") as stream:
        return json.load(stream, object_pairs_hook=unique_keys)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel")
    parser.add_argument("predictions")
    parser.add_argument("truth")
    args = parser.parse_args()
    try:
        summary = evaluate(*(read_document(path) for path in (args.panel, args.predictions, args.truth)))
    except (OSError, ValueError) as exc:
        # Parsing and OS exceptions can include paths or data. Keep CLI errors generic.
        print(f"Invalid scalar evaluation input ({type(exc).__name__}).", file=sys.stderr)
        return 2
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
