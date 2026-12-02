"""Regenerate 44 chromosome/cohort inputs from public Olt observer assays only."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

ARMS = ("rich_extended", "best_case")
SCALE = 100_000_000


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def prepare(fixture, work):
    sys.path.insert(0, str(fixture))
    import experiment as olt

    manifest, doc, catalog, basis = olt.inputs(fixture)
    work.mkdir(parents=True, exist_ok=False)
    ped = olt.pedigree_text(doc).encode()
    (work / "family.ped").write_bytes(ped)
    chromosomes = {}
    for index, marker in enumerate(catalog.values()):
        chromosomes.setdefault(marker.chromosome, []).append((index, marker))
    plan = {
        "target": manifest["target_id"],
        "cohorts": {},
        "chromosomes": {},
        "family_ped_sha256": sha(ped),
        "manifest_sha256": sha((fixture / "manifest.json").read_bytes()),
    }
    for chrom, indexed in chromosomes.items():
        if len(indexed) != 112:
            raise ValueError("incorrect marker count")
        subdir = work / f"chr{chrom:02}"
        subdir.mkdir()
        positions = [m.position for _, m in indexed]
        if not all(p2 > p1 for p1, p2 in zip(positions, positions[1:])):
            raise ValueError("nonmonotonic physical coordinates")
        switch = [
            -0.5 * math.expm1(-2 * (p2 - p1) / SCALE)
            for p1, p2 in zip(positions, positions[1:])
        ]
        from itertools import accumulate

        coords = [1 + round(x * SCALE) for x in accumulate(switch, initial=0.0)]
        data = "".join(
            f"{m.rsid} {chrom} {x}\n" for (_, m), x in zip(indexed, coords, strict=True)
        ).encode()
        (subdir / "chrom.map").write_bytes(data)
        info = {
            "physical_positions": positions,
            "rsids": [m.rsid for _, m in indexed],
            "r": switch,
            "rec_length": (coords[-1] - coords[0]) / SCALE,
            "map_sha256": sha(data),
            "genotypes": {},
        }
        for arm in manifest["scenarios"]:
            arm_id = arm["id"]
            if arm_id not in ARMS:
                continue
            ids = [o["id"] for o in arm["observed"]]
            if plan["target"] in ids:
                raise ValueError("forbidden target input")
            observed = {p: bytes(basis[p][i] for i, _ in indexed) for p in ids}
            genotype = olt.geno_file(observed)
            (subdir / (arm_id + ".geno")).write_bytes(genotype)
            info["genotypes"][arm_id] = sha(genotype)
            if arm_id not in plan["cohorts"]:
                plan["cohorts"][arm_id] = {
                    "ids": ids,
                    "reports": arm["observed"],
                    "all_marker_observed_sha256": sha(
                        olt.geno_file({p: basis[p] for p in ids})
                    ),
                }
        plan["chromosomes"][str(chrom)] = info
    if set(chromosomes) != set(range(1, 23)):
        raise ValueError("expected 22 autosomes")
    (work / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("fixture", type=Path)
    p.add_argument("work", type=Path)
    args = p.parse_args()
    prepare(args.fixture.resolve(), args.work.resolve())
