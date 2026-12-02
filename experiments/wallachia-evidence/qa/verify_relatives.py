"""Check the frozen relatives trial inputs and score Mendelian evidence separately from GP."""

import argparse
from collections import Counter
import csv
from decimal import Decimal
from graphlib import TopologicalSorter
import gzip
import hashlib
import json
from pathlib import Path
import zipfile

from mendelian import Observation, infer_locus, summarize


TARGET = "synthetic-vlad-iii"
FIRST_CHILD = "synthetic-mihnea-cel-rau"
SECOND_CHILD = "synthetic-vlad-son"
PANEL_SIZE = 2464
SEEDS = (1476, *range(22001, 22013))
THRESHOLD = Decimal("0.90")
GP_TOLERANCE = Decimal("0.000003")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dosage_vector(values):
    require(len(values) == PANEL_SIZE, "Unexpected number of loci.")
    require(all(value in {"0", "1", "2", "9"} for value in values), "Unexpected dosage code.")
    return tuple(None if value == "9" else int(value) for value in values)


def genotype_table(text):
    result = {}
    for line in text.splitlines():
        person, *values = line.split()
        require(person not in result, "More than one row for an observed person.")
        result[person] = dosage_vector(values)
    return result


def raw_genotype_rows(path):
    rows = path.read_bytes().splitlines(keepends=True)
    return {line.split(None, 1)[0].decode("utf-8"): line for line in rows}


def catalog_rows(path):
    catalog = path.read_bytes()
    rows = list(csv.DictReader(catalog.decode("utf-8").splitlines(), delimiter="\t"))
    require(len(rows) == PANEL_SIZE, "The marker catalog has the wrong number of sites.")
    require(len({row["rsid"] for row in rows}) == PANEL_SIZE, "Duplicate marker ID.")
    positions = [(int(row["chromosome"]), int(row["position"])) for row in rows]
    require(positions == sorted(set(positions)), "Markers are duplicated or out of physical order.")
    require({chromosome for chromosome, _ in positions} == set(range(1, 23)), "Unexpected chromosome set.")
    return hashlib.sha256(catalog).hexdigest(), rows


def original_target_calls(fixture, markers):
    by_id = {row["rsid"]: row for row in markers}
    manifest = json.loads((fixture / "manifest.json").read_text(encoding="utf-8"))
    target, = [sample for sample in manifest["samples"] if sample["person_id"] == TARGET]
    called = {}
    for provider, metadata in target["files"].items():
        path = fixture / metadata["path"]
        data = path.read_bytes()
        require(hashlib.sha256(data).hexdigest() == metadata["sha256"], "Unverified replay comparison report.")
        lines = [line for line in data.decode("utf-8").splitlines() if not line.startswith("#")]
        ancestry = provider == "ancestry"
        delimiter, missing = ("\t", "00") if ancestry else (",", "--")
        for rsid, chromosome, position, *columns in list(csv.reader(lines, delimiter=delimiter))[1:]:
            marker = by_id[rsid]
            require((chromosome, position) == (marker["chromosome"], marker["position"]), "Replay report markers disagree.")
            call = "".join(columns)
            if call != missing:
                require(len(call) == 2 and set(call) <= {marker["ref"], marker["alt"]}, "Invalid replay target genotype.")
                dosage = call.count(marker["alt"])
                require(dosage == called.setdefault(rsid, dosage), "Replay target reports disagree.")
    return tuple(called.get(marker["rsid"]) for marker in markers)


def read_pedigree(path):
    parents = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        person, father, mother = line.split()
        require(person not in parents, "Duplicate pedigree person.")
        parents[person] = tuple(parent for parent in (father, mother) if parent != "0")
        require(len(set(parents[person])) == len(parents[person]), "Duplicate parent in a pedigree row.")
    require(all(parent in parents for values in parents.values() for parent in values), "Unknown parent ID.")
    tuple(TopologicalSorter(parents).static_order())
    require(TARGET in parents, "Missing masked target.")
    return parents


def target_ancestors(parents):
    visited = set()
    pending = list(parents[TARGET])
    while pending:
        ancestor = pending.pop()
        if ancestor not in visited:
            visited.add(ancestor)
            pending.extend(parents[ancestor])
    return visited


def study_arms(parents):
    co_parents = {}
    for child, pair in parents.items():
        if TARGET in pair:
            require(len(pair) == 2, "Each modeled target child needs one distinct co-parent.")
            co_parents[child] = next(parent for parent in pair if parent != TARGET)
    require({FIRST_CHILD, SECOND_CHILD} <= co_parents.keys(), "Missing one of the original target children.")
    extra = co_parents.keys() - {FIRST_CHILD, SECOND_CHILD}
    require(len(extra) == 1, "Expected one extra child in the pedigree of every arm.")
    third_child, = extra
    require(len(set(co_parents.values())) == 3, "The modeled children share an unexpected co-parent.")
    mother1 = co_parents[FIRST_CHILD]
    mother2 = co_parents[SECOND_CHILD]
    arms = {
        "baseline": set(),
        "child3": {third_child},
        "mother1": {mother1},
        "mother2": {mother2},
        "mothers": {mother1, mother2},
        "mother1_child3": {mother1, third_child},
    }
    return co_parents, arms


def read_gp(path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        person, *values = line.split()
        require(person == TARGET, "A GP row belongs to a different person.")
        rows.append(tuple(Decimal(value) for value in values))
    require(len(rows) == 3 and all(len(row) == PANEL_SIZE for row in rows), "Expected three complete GP rows.")
    for per_marker in zip(*rows, strict=True):
        require(all(value.is_finite() and 0 <= value <= 1 for value in per_marker), "Invalid probability.")
        require(abs(sum(per_marker) - 1) <= GP_TOLERANCE, "Genotype probabilities do not sum to one.")
    return rows


def model_score(probabilities, evidence, comparable_truth, check_site=None):
    model = dict.fromkeys(("compared", "called", "correct", "correct_max", "incompatible_with_guarantees"), 0)
    display = dict.fromkeys(("direct_complete", "model_complete", "direct_partial", "unresolved"), 0)
    model["compared"] = len(comparable_truth)
    for marker, truth in comparable_truth.items():
        calls_at_marker = [row[marker] for row in probabilities]
        dosage = max(range(3), key=calls_at_marker.__getitem__)
        accepted = calls_at_marker[dosage] >= THRESHOLD
        direct = evidence[marker]
        model["correct_max"] += dosage == truth
        if accepted:
            model["called"] += 1
            model["correct"] += dosage == truth
            model["incompatible_with_guarantees"] += dosage not in direct.candidates
        if direct.state == "diploid":
            state = "direct_complete"
        elif accepted:
            state = "model_complete"
        elif direct.state == "partial":
            state = "direct_partial"
        else:
            state = "unresolved"
        display[state] += 1
        if check_site is not None:
            check_site(marker, truth, calls_at_marker, dosage if accepted else None, direct, state)
    model["display_states"] = display
    return model


def compare_site(record, seed, arm, marker, truth, gp, dosage, evidence, display):
    direct = {"diploid": "both", "unresolved": "unresolved"}.get(evidence.state)
    if evidence.state == "partial":
        direct = "one_alt" if evidence.copies[0] else "one_ref"
    letters = "".join((marker["ref"], marker["alt"])[copy] for copy in evidence.copies)
    expected = {
        "seed": str(seed), "arm": arm, "rsid": marker["rsid"], "ref": marker["ref"], "alt": marker["alt"],
        "truth_alt_dosage": str(truth), "called_at_0.90_alt_dosage": "" if dosage is None else str(dosage),
        "direct_evidence": direct, "direct_known_letters": letters, "display_status": display,
    }
    require(record is not None, "The published site table is missing a row.")
    require(all(record[key] == value for key, value in expected.items()),
            f"Published site row disagrees for {seed}, {arm}, {marker['rsid']}.")
    require([Decimal(record[key]) for key in ("prob_0", "prob_1", "prob_2")] == gp,
            f"Published GP disagrees for {seed}, {arm}, {marker['rsid']}.")


def compare_summary(record, result, seed, arm):
    model = result["probability_calls"]
    states = result["states"]
    pairs = {
        "scorable": model["compared"], "correct_max": model["correct_max"],
        "calls": model["called"], "correct_calls": model["correct"],
        "direct_full": states["diploid"], "direct_partial": states["partial"], "direct_neither": states["unresolved"],
        **{f"display_{name}": count for name, count in model["display_states"].items()},
    }
    require(all(int(record[key]) == value for key, value in pairs.items()), f"Published summary disagrees for {seed}, {arm}.")


def verify(directory, replay_observed=None, fixture=None, check_predictions=True, published=None):
    catalog_hash, markers = catalog_rows(directory / "markers.tsv")
    replay_target = None
    if fixture is not None:
        require((directory / "markers.tsv").read_bytes() == (fixture / "markers.tsv").read_bytes(),
                "The study uses a different panel than the published fixture.")
        replay_target = original_target_calls(fixture, markers)
    parents = read_pedigree(directory / "family.ped")
    co_parents, arms = study_arms(parents)
    disallowed = target_ancestors(parents) | {TARGET}
    absent_vector = (None,) * PANEL_SIZE
    case_rows = {}
    baseline_ids = None
    summaries, sites = published if published is not None else ({}, None)
    rows_corroborated = 0
    for seed in SEEDS:
        case = directory / str(seed)
        baseline_path = case / "baseline.geno"
        baseline = genotype_table(baseline_path.read_text(encoding="utf-8"))
        require(len(baseline) == 18, f"Seed {seed} changes the baseline cohort size.")
        require({FIRST_CHILD, SECOND_CHILD} <= baseline.keys(), f"Seed {seed} omits an original child.")
        if baseline_ids is None:
            baseline_ids = baseline.keys()
        require(baseline.keys() == baseline_ids, f"Seed {seed} changes the list of original observers.")
        if seed == 1476 and replay_observed is not None:
            require(baseline == replay_observed, "Seed 1476 baseline differs from prior trial observations.")

        raw_truth = (case / "comparison.txt").read_text(encoding="utf-8").split()
        if raw_truth and raw_truth[0] == TARGET:
            raw_truth = raw_truth[1:]
        truth = dosage_vector(raw_truth)
        if seed == 1476 and replay_target is not None:
            require(truth == replay_target, "Seed 1476 comparison mask or dosages differ from the published target.")
        comparable = {i: dosage for i, dosage in enumerate(truth) if dosage is not None}
        require(bool(comparable), f"Seed {seed} provides no comparable target loci.")

        previously_seen = dict(baseline)
        prior_raw_rows = raw_genotype_rows(baseline_path)
        per_arm = {}
        for arm, additions in arms.items():
            arm_path = case / f"{arm}.geno"
            genotypes = baseline if arm == "baseline" else genotype_table(arm_path.read_text(encoding="utf-8"))
            context = f"Seed {seed}, arm {arm}"
            require(baseline.keys().isdisjoint(additions), f"{context} treats an original person as an added observation.")
            require(genotypes.keys() == baseline.keys() | additions, f"{context} changes the wrong observations.")
            require(genotypes.keys() <= parents.keys(), f"{context} contains a person outside the fixed pedigree.")
            require(genotypes.keys().isdisjoint(disallowed), f"{context} exposes a masked target or ancestor.")
            binary_rows = raw_genotype_rows(arm_path)
            for person, values in genotypes.items():
                require(values == previously_seen.setdefault(person, values), f"{context} changes a passive genotype or mask.")
                raw_row = binary_rows[person]
                require(raw_row == prior_raw_rows.setdefault(person, raw_row), f"{context} changes a passive row's bytes.")

            inferred = {}
            for marker in range(PANEL_SIZE):
                observations = [
                    Observation(genotypes.get(child, absent_vector)[marker], genotypes.get(other_parent, absent_vector)[marker])
                    for child, other_parent in co_parents.items()
                ]
                inferred[marker] = infer_locus(observations)
                require(inferred[marker].state != "conflict", f"{context} contains impossible child transmission at index {marker}.")
            compared = {marker: inferred[marker] for marker in comparable}
            result = summarize(list(comparable), compared, comparable)
            require(result["incompatible_truth"] == 0, f"{context} logically excludes the target comparison at some loci.")
            result["full_panel_states"] = dict(Counter(row.state for row in inferred.values()))
            if check_predictions:
                def check_site(index, truth_dosage, gp, predicted, direct, state):
                    compare_site(next(sites, None), seed, arm, markers[index], truth_dosage, gp, predicted, direct, state)

                site_checker = check_site if sites is not None else None
                result["probability_calls"] = model_score(read_gp(case / f"{arm}.prob.tsv"), inferred, comparable, site_checker)
                if sites is not None:
                    compare_summary(summaries.pop((seed, arm)), result, seed, arm)
                    rows_corroborated += len(comparable)
            per_arm[arm] = result

        case_rows[str(seed)] = {
            "comparison_mask_sha256": hashlib.sha256(bytes(dosage is not None for dosage in truth)).hexdigest(),
            "arms": per_arm,
        }

    if sites is not None:
        require(next(sites, None) is None and not summaries, "The published tables include extra rows.")

    return {
        "target": TARGET,
        "co_parents": co_parents,
        "input_observers": sorted(baseline_ids),
        "marker_count": PANEL_SIZE,
        "catalog_sha256": catalog_hash,
        "pedigree_sha256": hashlib.sha256((directory / "family.ped").read_bytes()).hexdigest(),
        "comparison_policy": "Count only observed target comparison genotypes. The same mask is used for all arms of a seed.",
        "model_cutoff": str(THRESHOLD),
        "published_site_rows_verified": rows_corroborated,
        "cases": case_rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--prior-archive", type=Path, help="Check the seed-1476 observations against the earlier trial")
    parser.add_argument("--fixture", type=Path, help="Check the catalog and seed-1476 comparison against the original fixture")
    parser.add_argument("--inputs-only", action="store_true", help="Do not require GP exports from AlphaPeel")
    parser.add_argument("--results", type=Path, help="Cross-check summary and site tables from the published study")
    args = parser.parse_args()
    previous = None
    if args.prior_archive is not None:
        with zipfile.ZipFile(args.prior_archive) as archive:
            previous = genotype_table(archive.read("input/all.geno").decode("utf-8"))
    if args.results is not None:
        require(not args.inputs_only, "Published tables require GP checks.")
        with (args.results / "by_seed.csv").open(newline="", encoding="utf-8") as source:
            rows = list(csv.DictReader(source))
        summaries = {(int(row["seed"]), row["arm"]): row for row in rows}
        require(len(summaries) == len(rows), "Duplicate published summary.")
        with gzip.open(args.results / "site_evidence.csv.gz", "rt", newline="", encoding="utf-8") as source:
            result = verify(args.directory, previous, args.fixture, published=(summaries, csv.DictReader(source)))
    else:
        result = verify(args.directory, previous, args.fixture, not args.inputs_only)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
