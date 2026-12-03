"""Independent exact Mendelian checks using the published synthetic source assays."""

import csv
from collections import Counter, defaultdict
import gzip
import hashlib
from itertools import product
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
FAMILIES = {
    "wallachia": (None, 18),
    "transylvania": ("add_target_parents", 6),
    "olt": ("rich_extended", 83),
}
GAMETES = ({0}, {0, 1}, {1})
MODEL = tuple((father, mother, child) for father, mother, child in product(range(3), repeat=3)
              if child in {a + b for a in GAMETES[father] for b in GAMETES[mother]})


def verified_path(directory, entry):
    path = directory / entry["path"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
        raise ValueError(f"Input bytes differ from the manifest for {path.name}")
    return path


def assay(directory, entry, catalog):
    path = verified_path(directory, entry)
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as stream:
        rows = (row for row in stream if not row.startswith("#"))
        if path.name.endswith((".txt", ".txt.gz")):
            calls = ((x["rsid"], x["allele1"] + x["allele2"])
                     for x in csv.DictReader(rows, delimiter="\t"))
        else:
            calls = ((x["RSID"], x["RESULT"]) for x in csv.DictReader(rows))
        dosage = {}
        for rsid, pair in calls:
            if pair in ("00", "--"):
                continue
            marker = catalog[rsid]
            if rsid in dosage or len(pair) != 2 or not set(pair) <= {marker["ref"], marker["alt"]}:
                raise ValueError(f"Invalid assay call for {rsid} in {path.name}")
            dosage[rsid] = pair.count(marker["alt"])
    return dosage


def observed_entries(manifest, scenario):
    if scenario is not None:
        return {sample["id"]: sample
                for group in manifest["scenarios"] if group["id"] == scenario
                for sample in group["observed"]}
    by_path = {file["path"]: file for sample in manifest["samples"] for file in sample["files"].values()}
    group = manifest["observed_cohort"]
    return {person: by_path[path] for person, path in zip(group["person_ids"], group["input_files"], strict=True)}


def factors_for_target(pedigree, target):
    parents = defaultdict(dict)
    connected = defaultdict(set)
    for edge in pedigree["relationships"]:
        if edge["status"] == "supported" and edge["kind"] == "biological":
            parent, child = edge["parent_id"], edge["child_id"]
            assert edge["parent_role"] not in parents[child]
            parents[child][edge["parent_role"]] = parent
            connected[parent].add(child)
            connected[child].add(parent)
    people = {target}
    pending = [target]
    while pending:
        for neighbor in connected[pending.pop()] - people:
            pending.append(neighbor)
            people.add(neighbor)
    names = sorted(people)
    indices = {person: index for index, person in enumerate(names)}
    factors = []
    for child in names:
        if child not in parents:
            continue
        pedigree_roles = parents[child]
        if len(pedigree_roles) == 1:
            # Project out the unconstrained missing parent. This preserves exactly
            # the parent/child pairs extendable to a genotype at the missing role.
            role, known = next(iter(pedigree_roles.items()))
            index = 0 if role == "father" else 1
            pairs = tuple(sorted({(row[index], row[2]) for row in MODEL}))
            factors.append(((indices[known], indices[child]), pairs))
        else:
            factors.append(((indices[pedigree_roles["father"]], indices[pedigree_roles["mother"]],
                             indices[child]), MODEL))
    return names, indices[target], factors


def feasible(domains, factors):
    remaining = []
    for indices, permitted in factors:
        remaining.append((indices, permitted))
    while True:
        updated = False
        next_remaining = []
        for indices, permitted in remaining:
            matching = [row for row in permitted
                        if all(genotype in domains[i] for i, genotype in zip(indices, row))]
            if not matching:
                return False
            for i, values in zip(indices, zip(*matching)):
                permitted_values = set(values)
                if permitted_values != domains[i]:
                    domains[i] = permitted_values
                    updated = True
            combinations = 1
            for i in indices:
                combinations *= len(domains[i])
            if len(matching) != combinations:
                next_remaining.append((indices, matching))
        remaining = next_remaining
        if not updated:
            break
    if not remaining:
        return True

    # Generalized arc consistency can leave an impossible cycle. Branch only on
    # variables in the surviving factors and require a complete joint solution.
    candidates = {i for indices, _ in remaining for i in indices if len(domains[i]) > 1}
    branch = min(candidates, key=lambda i: (len(domains[i]), i))
    for genotype in domains[branch]:
        assignment = domains.copy()
        assignment[branch] = {genotype}
        if feasible(assignment, remaining):
            return True
    return False


def present_calls(options, ref, alt):
    if not options:
        return "conflict", []
    if len(options) == 1:
        alt_count = options[0]
        return "two_copy", [ref] * (2 - alt_count) + [alt] * alt_count
    if 2 not in options:
        return "one_copy", [ref]
    if 0 not in options:
        return "one_copy", [alt]
    return "unresolved", []


def expected_result(family):
    directory = ROOT / "fixtures" / "synthetic" / family
    manifest = json.loads((directory / "manifest.json").read_bytes())
    pedigree = json.loads((directory / "pedigree.json").read_bytes())
    assert manifest["synthetic"] and pedigree["synthetic"]
    target = manifest["target_id"]
    assert pedigree["target_id"] == target
    catalog_path = verified_path(directory, manifest["catalog"])
    with catalog_path.open(newline="") as source:
        catalog = {row["rsid"]: row for row in csv.DictReader(source, delimiter="\t")}
    assert len(catalog) == 2464
    scenario, cohort_size = FAMILIES[family]
    entries = observed_entries(manifest, scenario)
    assert target not in entries and len(entries) == cohort_size
    names, target_index, factors = factors_for_target(pedigree, target)
    observations = [assay(directory, entries[person], catalog) if person in entries else {} for person in names]
    predictions = []
    counts = Counter()
    for rsid, marker in catalog.items():
        domains = [{sample[rsid]} if rsid in sample else {0, 1, 2} for sample in observations]
        options = []
        for dosage in range(3):
            assignment = domains.copy()
            assignment[target_index] = {dosage}
            if feasible(assignment, factors):
                options.append(dosage)
        state, alleles = present_calls(options, marker["ref"], marker["alt"])
        counts[state] += 1
        predictions.append((rsid, marker, state, sorted(alleles), options))
    summary = {"total": len(catalog), **{state: counts[state]
               for state in ("two_copy", "one_copy", "unresolved", "conflict")}}
    sources = {person: {"path": entry["path"], "sha256": entry["sha256"],
                         "vendor": entry["path"].split("/")[1]}
               for person, entry in entries.items()}
    return {"target": target, "assembly": manifest["assembly"], "sources": sources,
            "pedigree_sha256": hashlib.sha256((directory / "pedigree.json").read_bytes()).hexdigest(),
            "catalog_sha256": manifest["catalog"]["sha256"], "summary": summary, "predictions": predictions}


def compare_result(test, observed, expected):
    test.assertEqual(observed["target_id"], expected["target"])
    test.assertEqual(observed["assembly"], expected["assembly"])
    test.assertEqual(observed["summary"], expected["summary"])
    test.assertEqual(len(observed["calls"]), len(expected["predictions"]))
    for actual, (rsid, marker, state, alleles, options) in zip(observed["calls"], expected["predictions"], strict=True):
        test.assertEqual(actual["marker_id"], rsid)
        test.assertEqual(str(actual["chromosome"]), marker["chromosome"], rsid)
        test.assertEqual(actual["position"], int(marker["position"]), rsid)
        test.assertEqual((actual["ref_allele"], actual["alt_allele"]), (marker["ref"], marker["alt"]), rsid)
        test.assertEqual((actual["state"], sorted(actual["alleles"]), actual["feasible_alt_dosages"]),
                         (state, alleles, options), rsid)
