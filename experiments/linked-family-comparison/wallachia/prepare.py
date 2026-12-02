"""Recreate the published 13 synthetic genomes, stage observer-only inputs and map."""

import argparse
from contextlib import redirect_stdout
import csv
import hashlib
from itertools import accumulate, groupby
import json
import math
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(repo, work, prospective=False):
    fixture = repo / "fixtures/synthetic/wallachia"
    study = repo / "experiments/wallachia-evidence"
    sys.path[:0] = [str(study / "relatives"), str(study / "original")]
    import family_study as previous
    from trace_original import FROZEN

    if prospective:
        previous.SEEDS = (33001,)

    work.mkdir(parents=True, exist_ok=False)
    inputs = work / "inputs"
    inputs.mkdir()
    scoring = work / "scoring"
    scoring.mkdir()
    outputs = work / "runs"
    outputs.mkdir()
    manifest = json.loads((fixture / "manifest.json").read_bytes())
    with (fixture / "markers.tsv").open() as f:
        catalog = list(csv.DictReader(f, delimiter="\t"))
    target = manifest["target_id"]
    observed = manifest["observed_cohort"]["person_ids"]
    inputfiles = manifest["observed_cohort"]["input_files"]
    files = {
        entry["path"]: entry
        for sample in manifest["samples"]
        for entry in sample["files"].values()
    }
    sample_hashes = {p: sha(fixture / p) for p in inputfiles}
    if any(files[p]["sha256"] != v for p, v in sample_hashes.items()):
        raise ValueError("changed observer assay")
    (inputs / "markers.tsv").write_bytes((fixture / "markers.tsv").read_bytes())
    plan = {
        "target": target,
        "seeds": list(previous.SEEDS),
        "cohorts": {},
        "observer_reports": sample_hashes,
        "chromosomes": {},
        "marker_sha256": sha(fixture / "markers.tsv"),
        "pedigree_sha256": {},
        "inputs": {},
        "original_pedigree_sha256": sha(fixture / "pedigree.json"),
    }
    for chrom, group in groupby(catalog, key=lambda m: int(m["chromosome"])):
        markers = list(group)
        if len(markers) != 112:
            raise ValueError("incorrect chromosome panel")
        bp = [int(m["position"]) for m in markers]
        dm = [(b - a) / 1e8 for a, b in zip(bp, bp[1:])]
        if min(dm) <= 0:
            raise ValueError("nonmonotonic coordinates")
        rates = [-math.expm1(-2 * d) / 2 for d in dm]
        coords = [1 + round(1e8 * t) for t in accumulate(rates, initial=0.0)]
        mapfile = inputs / f"chr{chrom:02}.map"
        mapfile.write_text(
            "".join(
                f"{m['rsid']} {chrom} {x}\n"
                for m, x in zip(markers, coords, strict=True)
            )
        )
        plan["chromosomes"][chrom] = {
            "rsids": [m["rsid"] for m in markers],
            "physical_bp": bp,
            "switch_rates": rates,
            "rec_length": (coords[-1] - coords[0]) / 1e8,
            "map_sha256": sha(mapfile),
        }
    if len(plan["chromosomes"]) != 22:
        raise ValueError("expected 22 chromosomes")
    with tempfile.TemporaryDirectory(prefix="dacia-wallachia-prep-") as temporary:
        tmp = Path(temporary)
        previous.prepare(SimpleNamespace(repo=repo, work=tmp))
        augmented = (tmp / "family.ped").read_text().splitlines(keepends=True)
        last = augmented[-2:]
        if last != [
            f"{previous.MOM3} 0 0\n",
            f"{previous.SON3} {target} {previous.MOM3}\n",
        ]:
            raise ValueError("augmented pedigree changed")
        for kind, rows in (("original", augmented[:-2]), ("augmented", augmented)):
            ped = inputs / (kind + ".ped")
            ped.write_text("".join(rows))
            plan["pedigree_sha256"][kind] = sha(ped)
        if sha(inputs / "original.ped") != FROZEN["input/family.ped"]:
            raise ValueError("original model pedigree differs")
        parents = {
            who: [a for a in (father, mother) if a != "0"]
            for who, father, mother in (s.split() for s in augmented)
        }
        excluded = {target}
        todo = [target]
        while todo:
            for p in parents[todo.pop()]:
                if p not in excluded:
                    excluded.add(p)
                    todo.append(p)
        for seed in previous.SEEDS:
            here = inputs / str(seed)
            here.mkdir()
            truth = tmp / str(seed) / "comparison.txt"
            (scoring / f"{seed}.txt").write_bytes(truth.read_bytes())
            cases = {}
            for case, extra in previous.ARMS.items():
                ids = [*observed, *extra]
                src = tmp / str(seed) / (case + ".geno")
                if [
                    l.split(" ", 1)[0] for l in src.read_text().splitlines()
                ] != ids or excluded.intersection(ids):
                    raise ValueError("unexpected or forbidden engine inputs")
                (here / (case + ".geno")).write_bytes(src.read_bytes())
                cases[case] = sha(src)
                plan["cohorts"][case] = ids
            if seed == 1476:
                if cases["baseline"] != FROZEN["input/all.geno"]:
                    raise ValueError("original 18-report dosage hash differs")
                cases["historical_18"] = cases["baseline"]
                plan["cohorts"]["historical_18"] = observed
            plan["inputs"][seed] = cases
    (inputs / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    print(
        "Prepared",
        sum(len(cases) for cases in plan["inputs"].values()),
        "fixed cohort/genome cases.",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument(
        "--prospective", action="store_true", help="run only prospective seed 33001"
    )
    a = p.parse_args()
    prepare(a.repo.resolve(), a.work.resolve(), a.prospective)
